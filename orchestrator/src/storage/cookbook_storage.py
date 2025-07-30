"""
Vector database storage system for the Cookbook - Phase 4.1 implementation.

This module provides the storage layer for recipes using a combination of
vector embeddings for semantic search and traditional database storage
for structured data.
"""

import asyncio
import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import sqlite3
import pickle
import hashlib

import numpy as np
from loguru import logger

from ..models.recipe import (
    Recipe, RecipeSearchQuery, RecipeSearchResult, 
    RecipeStatus, RecipeValidationResult, RecipeExecutionResult
)


class VectorEmbedding:
    """Simple vector embedding implementation using numpy"""
    
    def __init__(self, vector: np.ndarray, metadata: Dict[str, Any]):
        self.vector = vector
        self.metadata = metadata
    
    def similarity(self, other: 'VectorEmbedding') -> float:
        """Calculate cosine similarity between embeddings"""
        dot_product = np.dot(self.vector, other.vector)
        norm_a = np.linalg.norm(self.vector)
        norm_b = np.linalg.norm(other.vector)
        return dot_product / (norm_a * norm_b) if norm_a * norm_b > 0 else 0.0


class SimpleTextEmbedder:
    """Simple text embedding implementation for development"""
    
    def __init__(self, embedding_dim: int = 384):
        self.embedding_dim = embedding_dim
    
    def embed_text(self, text: str) -> np.ndarray:
        """Generate a simple embedding for text"""
        # Simple hash-based embedding for development
        # In production, this would use a proper embedding model
        hash_obj = hashlib.sha256(text.encode())
        hash_bytes = hash_obj.digest()
        
        # Convert hash to numpy array
        embedding = np.zeros(self.embedding_dim)
        for i, byte in enumerate(hash_bytes):
            if i >= self.embedding_dim:
                break
            embedding[i] = byte / 255.0
        
        # Normalize
        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm
        
        return embedding


class CookbookStorage:
    """Vector database storage for recipes"""
    
    def __init__(self, storage_path: str = "data/cookbook"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.embedder = SimpleTextEmbedder()
        self.db_path = self.storage_path / "recipes.db"
        self.embeddings_path = self.storage_path / "embeddings.pkl"
        
        # Initialize database
        self._init_database()
        self._load_embeddings()
    
    def _init_database(self):
        """Initialize SQLite database for recipe storage"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create recipes table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS recipes (
                recipe_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                version TEXT NOT NULL,
                status TEXT NOT NULL,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                usage_count INTEGER DEFAULT 0,
                success_rate REAL DEFAULT 1.0,
                quality_score REAL DEFAULT 1.0,
                last_validated TEXT,
                validation_status TEXT DEFAULT 'pending',
                source_task_id TEXT,
                source_agent_id TEXT,
                recipe_data TEXT NOT NULL
            )
        ''')
        
        # Create tags table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS recipe_tags (
                recipe_id TEXT,
                tag TEXT,
                PRIMARY KEY (recipe_id, tag),
                FOREIGN KEY (recipe_id) REFERENCES recipes (recipe_id)
            )
        ''')
        
        # Create context dependencies table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS recipe_dependencies (
                recipe_id TEXT,
                dep_type TEXT,
                dep_name TEXT,
                version_constraint TEXT,
                description TEXT,
                PRIMARY KEY (recipe_id, dep_type, dep_name),
                FOREIGN KEY (recipe_id) REFERENCES recipes (recipe_id)
            )
        ''')
        
        # Create execution history table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS execution_history (
                execution_id TEXT PRIMARY KEY,
                recipe_id TEXT NOT NULL,
                success BOOLEAN NOT NULL,
                execution_time REAL NOT NULL,
                executed_at TEXT NOT NULL,
                parameter_values TEXT,
                output TEXT,
                errors TEXT,
                FOREIGN KEY (recipe_id) REFERENCES recipes (recipe_id)
            )
        ''')
        
        # Create indexes
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_recipes_status ON recipes (status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_recipes_quality ON recipes (quality_score)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_recipes_success_rate ON recipes (success_rate)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tags_tag ON recipe_tags (tag)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_deps_name ON recipe_dependencies (dep_name)')
        
        conn.commit()
        conn.close()
    
    def _load_embeddings(self):
        """Load embeddings from disk"""
        if self.embeddings_path.exists():
            try:
                with open(self.embeddings_path, 'rb') as f:
                    self.embeddings = pickle.load(f)
            except Exception as e:
                logger.warning(f"Failed to load embeddings: {e}")
                self.embeddings = {}
        else:
            self.embeddings = {}
    
    def _save_embeddings(self):
        """Save embeddings to disk"""
        try:
            with open(self.embeddings_path, 'wb') as f:
                pickle.dump(self.embeddings, f)
        except Exception as e:
            logger.error(f"Failed to save embeddings: {e}")
    
    def _generate_recipe_embedding(self, recipe: Recipe) -> VectorEmbedding:
        """Generate embedding for a recipe"""
        # Combine text fields for embedding
        text_parts = [
            recipe.name,
            recipe.description,
            " ".join(recipe.tags),
            " ".join([step.description for step in recipe.steps]),
            " ".join([dep.name for dep in recipe.context_dependencies])
        ]
        text = " ".join(text_parts)
        
        vector = self.embedder.embed_text(text)
        metadata = {
            "recipe_id": recipe.recipe_id,
            "name": recipe.name,
            "tags": recipe.tags,
            "dependencies": [dep.name for dep in recipe.context_dependencies]
        }
        
        return VectorEmbedding(vector, metadata)
    
    async def save_recipe(self, recipe: Recipe) -> bool:
        """Save a recipe to storage"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Insert recipe
            cursor.execute('''
                INSERT OR REPLACE INTO recipes (
                    recipe_id, name, description, version, status, created_by,
                    created_at, updated_at, usage_count, success_rate, quality_score,
                    last_validated, validation_status, source_task_id, source_agent_id, recipe_data
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                recipe.recipe_id, recipe.name, recipe.description, recipe.version,
                recipe.status.value, recipe.created_by, recipe.created_at.isoformat(),
                recipe.updated_at.isoformat(), recipe.usage_count, recipe.success_rate,
                recipe.quality_score, recipe.last_validated.isoformat() if recipe.last_validated else None,
                recipe.validation_status, recipe.source_task_id, recipe.source_agent_id,
                json.dumps(recipe.to_dict())
            ))
            
            # Insert tags
            cursor.execute('DELETE FROM recipe_tags WHERE recipe_id = ?', (recipe.recipe_id,))
            for tag in recipe.tags:
                cursor.execute('INSERT INTO recipe_tags (recipe_id, tag) VALUES (?, ?)', (recipe.recipe_id, tag))
            
            # Insert dependencies
            cursor.execute('DELETE FROM recipe_dependencies WHERE recipe_id = ?', (recipe.recipe_id,))
            for dep in recipe.context_dependencies:
                cursor.execute('''
                    INSERT INTO recipe_dependencies 
                    (recipe_id, dep_type, dep_name, version_constraint, description)
                    VALUES (?, ?, ?, ?, ?)
                ''', (recipe.recipe_id, dep.type, dep.name, dep.version_constraint, dep.description))
            
            conn.commit()
            conn.close()
            
            # Update embeddings
            embedding = self._generate_recipe_embedding(recipe)
            self.embeddings[recipe.recipe_id] = embedding
            self._save_embeddings()
            
            logger.info(f"Saved recipe {recipe.recipe_id}: {recipe.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save recipe {recipe.recipe_id}: {e}")
            return False
    
    async def get_recipe(self, recipe_id: str) -> Optional[Recipe]:
        """Retrieve a recipe by ID"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('SELECT recipe_data FROM recipes WHERE recipe_id = ?', (recipe_id,))
            result = cursor.fetchone()
            
            if result:
                recipe_data = json.loads(result[0])
                recipe = Recipe.from_dict(recipe_data)
                conn.close()
                return recipe
            
            conn.close()
            return None
            
        except Exception as e:
            logger.error(f"Failed to get recipe {recipe_id}: {e}")
            return None
    
    async def search_recipes(self, query: RecipeSearchQuery) -> List[RecipeSearchResult]:
        """Search recipes using vector similarity and filters"""
        try:
            # Generate query embedding
            query_embedding = self._generate_recipe_embedding(
                Recipe(
                    name=query.query,
                    description=query.query,
                    created_by="search",
                    steps=[],
                    tags=query.tags or []
                )
            )
            
            # Get all recipes
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Build filter conditions
            conditions = ["1=1"]
            params = []
            
            if query.status:
                conditions.append("r.status = ?")
                params.append(query.status.value)
            
            if query.min_quality_score is not None:
                conditions.append("r.quality_score >= ?")
                params.append(query.min_quality_score)
            
            if query.min_success_rate is not None:
                conditions.append("r.success_rate >= ?")
                params.append(query.min_success_rate)
            
            if query.tags:
                placeholders = ",".join(["?"] * len(query.tags))
                conditions.append(f"r.recipe_id IN (SELECT recipe_id FROM recipe_tags WHERE tag IN ({placeholders}))")
                params.extend(query.tags)
            
            if query.context_dependencies:
                placeholders = ",".join(["?"] * len(query.context_dependencies))
                conditions.append(f"r.recipe_id IN (SELECT recipe_id FROM recipe_dependencies WHERE dep_name IN ({placeholders}))")
                params.extend(query.context_dependencies)
            
            # Execute query
            where_clause = " AND ".join(conditions)
            cursor.execute(f'''
                SELECT r.recipe_data FROM recipes r WHERE {where_clause}
                ORDER BY r.quality_score DESC, r.success_rate DESC
                LIMIT ?
            ''', params + [query.limit])
            
            results = []
            for row in cursor.fetchall():
                recipe_data = json.loads(row[0])
                recipe = Recipe.from_dict(recipe_data)
                
                # Calculate similarity score
                if recipe.recipe_id in self.embeddings:
                    recipe_embedding = self.embeddings[recipe.recipe_id]
                    similarity = query_embedding.similarity(recipe_embedding)
                else:
                    similarity = 0.0
                
                # Generate match reasons
                match_reasons = []
                if query.tags:
                    common_tags = set(recipe.tags) & set(query.tags)
                    if common_tags:
                        match_reasons.append(f"Matches tags: {', '.join(common_tags)}")
                
                if query.context_dependencies:
                    recipe_deps = {dep.name for dep in recipe.context_dependencies}
                    common_deps = recipe_deps & set(query.context_dependencies)
                    if common_deps:
                        match_reasons.append(f"Matches dependencies: {', '.join(common_deps)}")
                
                if similarity > 0.5:
                    match_reasons.append(f"Semantic similarity: {similarity:.2f}")
                
                results.append(RecipeSearchResult(
                    recipe=recipe,
                    relevance_score=similarity,
                    match_reasons=match_reasons
                ))
            
            conn.close()
            
            # Sort by relevance score
            results.sort(key=lambda x: x.relevance_score, reverse=True)
            return results[:query.limit]
            
        except Exception as e:
            logger.error(f"Failed to search recipes: {e}")
            return []
    
    async def update_recipe_usage(self, recipe_id: str, success: bool) -> bool:
        """Update recipe usage statistics"""
        try:
            recipe = await self.get_recipe(recipe_id)
            if not recipe:
                return False
            
            recipe.update_usage_stats(success)
            return await self.save_recipe(recipe)
            
        except Exception as e:
            logger.error(f"Failed to update recipe usage {recipe_id}: {e}")
            return False
    
    async def save_execution_result(self, result: RecipeExecutionResult) -> bool:
        """Save recipe execution result"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO execution_history (
                    execution_id, recipe_id, success, execution_time, executed_at,
                    parameter_values, output, errors
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                result.execution_id, result.recipe_id, result.success,
                result.execution_time, result.executed_at.isoformat(),
                json.dumps(result.parameter_values), json.dumps(result.output),
                json.dumps(result.errors)
            ))
            
            conn.commit()
            conn.close()
            
            # Update recipe usage stats
            await self.update_recipe_usage(result.recipe_id, result.success)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to save execution result: {e}")
            return False
    
    async def get_recipe_stats(self, recipe_id: str) -> Optional[Dict[str, Any]]:
        """Get statistics for a recipe"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get execution history
            cursor.execute('''
                SELECT success, execution_time, executed_at, errors
                FROM execution_history 
                WHERE recipe_id = ?
                ORDER BY executed_at DESC
                LIMIT 100
            ''', (recipe_id,))
            
            executions = cursor.fetchall()
            conn.close()
            
            if not executions:
                return None
            
            total_executions = len(executions)
            successful_executions = sum(1 for e in executions if e[0])
            avg_execution_time = sum(e[1] for e in executions) / total_executions
            recent_errors = [e[3] for e in executions[:10] if e[3]]
            
            return {
                "total_executions": total_executions,
                "successful_executions": successful_executions,
                "success_rate": successful_executions / total_executions,
                "avg_execution_time": avg_execution_time,
                "recent_errors": recent_errors
            }
            
        except Exception as e:
            logger.error(f"Failed to get recipe stats {recipe_id}: {e}")
            return None
    
    async def list_recipes(self, status: Optional[RecipeStatus] = None, limit: int = 100) -> List[Recipe]:
        """List recipes with optional filtering"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            if status:
                cursor.execute('''
                    SELECT recipe_data FROM recipes 
                    WHERE status = ? 
                    ORDER BY updated_at DESC 
                    LIMIT ?
                ''', (status.value, limit))
            else:
                cursor.execute('''
                    SELECT recipe_data FROM recipes 
                    ORDER BY updated_at DESC 
                    LIMIT ?
                ''', (limit,))
            
            recipes = []
            for row in cursor.fetchall():
                recipe_data = json.loads(row[0])
                recipes.append(Recipe.from_dict(recipe_data))
            
            conn.close()
            return recipes
            
        except Exception as e:
            logger.error(f"Failed to list recipes: {e}")
            return []
    
    async def delete_recipe(self, recipe_id: str) -> bool:
        """Delete a recipe"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Delete from all tables
            cursor.execute('DELETE FROM execution_history WHERE recipe_id = ?', (recipe_id,))
            cursor.execute('DELETE FROM recipe_tags WHERE recipe_id = ?', (recipe_id,))
            cursor.execute('DELETE FROM recipe_dependencies WHERE recipe_id = ?', (recipe_id,))
            cursor.execute('DELETE FROM recipes WHERE recipe_id = ?', (recipe_id,))
            
            conn.commit()
            conn.close()
            
            # Remove from embeddings
            if recipe_id in self.embeddings:
                del self.embeddings[recipe_id]
                self._save_embeddings()
            
            logger.info(f"Deleted recipe {recipe_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete recipe {recipe_id}: {e}")
            return False 