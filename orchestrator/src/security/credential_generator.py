"""
Credential Generator for Orchestrator AI.

This module provides secure credential generation for various types
of credentials used in the system.
"""

import os
import secrets
import string
import hashlib
import base64
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization
from cryptography import x509
from cryptography.x509.oid import NameOID
from loguru import logger

from ..models.security import CredentialType, AuthenticationMethod, SecurityLevel


class CredentialGenerator:
    """
    Secure credential generator for various credential types.
    
    Features:
    - API key generation
    - JWT token generation
    - SSH key pair generation
    - SSL certificate generation
    - OAuth2 client secret generation
    - Database password generation
    - Secure random generation
    - Credential validation
    """
    
    def __init__(self):
        """Initialize the credential generator"""
        self._generated_credentials: Dict[str, Dict[str, Any]] = {}
        
    def generate_api_key(
        self,
        prefix: str = "orch",
        length: int = 32,
        include_special_chars: bool = True
    ) -> str:
        """
        Generate a secure API key.
        
        Args:
            prefix: Prefix for the API key
            length: Length of the key (excluding prefix)
            include_special_chars: Whether to include special characters
            
        Returns:
            Generated API key
        """
        try:
            # Define character set
            chars = string.ascii_letters + string.digits
            if include_special_chars:
                chars += "!@#$%^&*()_+-=[]{}|;:,.<>?"
            
            # Generate random key
            key = ''.join(secrets.choice(chars) for _ in range(length))
            
            # Add prefix and separator
            api_key = f"{prefix}_{key}"
            
            # Store for tracking
            self._generated_credentials[api_key] = {
                "type": "api_key",
                "generated_at": datetime.utcnow().isoformat(),
                "length": len(api_key),
                "prefix": prefix
            }
            
            return api_key
            
        except Exception as e:
            logger.error(f"Error generating API key: {e}")
            raise
    
    def generate_jwt_secret(
        self,
        length: int = 64
    ) -> str:
        """
        Generate a secure JWT secret.
        
        Args:
            length: Length of the secret
            
        Returns:
            Generated JWT secret
        """
        try:
            # Generate cryptographically secure random bytes
            secret_bytes = secrets.token_bytes(length)
            
            # Convert to base64 for storage
            secret = base64.urlsafe_b64encode(secret_bytes).decode('utf-8')
            
            # Store for tracking
            self._generated_credentials[secret] = {
                "type": "jwt_secret",
                "generated_at": datetime.utcnow().isoformat(),
                "length": len(secret)
            }
            
            return secret
            
        except Exception as e:
            logger.error(f"Error generating JWT secret: {e}")
            raise
    
    def generate_ssh_key_pair(
        self,
        key_type: str = "rsa",
        key_size: int = 2048,
        passphrase: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Generate an SSH key pair.
        
        Args:
            key_type: Type of key (rsa, ed25519)
            key_size: Size of the key in bits
            passphrase: Optional passphrase for the private key
            
        Returns:
            Dictionary containing public and private keys
        """
        try:
            if key_type == "rsa":
                # Generate RSA key pair
                private_key = rsa.generate_private_key(
                    public_exponent=65537,
                    key_size=key_size
                )
                public_key = private_key.public_key()
                
                # Serialize private key
                private_pem = private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.BestAvailableEncryption(passphrase.encode()) if passphrase else serialization.NoEncryption()
                )
                
                # Serialize public key
                public_pem = public_key.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                )
                
            elif key_type == "ed25519":
                # Generate Ed25519 key pair
                from cryptography.hazmat.primitives.asymmetric import ed25519
                private_key = ed25519.Ed25519PrivateKey.generate()
                public_key = private_key.public_key()
                
                # Serialize private key
                private_pem = private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.BestAvailableEncryption(passphrase.encode()) if passphrase else serialization.NoEncryption()
                )
                
                # Serialize public key
                public_pem = public_key.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                )
                
            else:
                raise ValueError(f"Unsupported key type: {key_type}")
            
            # Store for tracking
            key_id = hashlib.sha256(public_pem).hexdigest()[:16]
            self._generated_credentials[key_id] = {
                "type": "ssh_key_pair",
                "key_type": key_type,
                "key_size": key_size,
                "has_passphrase": bool(passphrase),
                "generated_at": datetime.utcnow().isoformat()
            }
            
            return {
                "private_key": private_pem.decode('utf-8'),
                "public_key": public_pem.decode('utf-8'),
                "key_id": key_id
            }
            
        except Exception as e:
            logger.error(f"Error generating SSH key pair: {e}")
            raise
    
    def generate_ssl_certificate(
        self,
        common_name: str,
        organization: str = "Orchestrator AI",
        country: str = "US",
        state: str = "CA",
        city: str = "San Francisco",
        validity_days: int = 365
    ) -> Dict[str, str]:
        """
        Generate a self-signed SSL certificate.
        
        Args:
            common_name: Common name for the certificate
            organization: Organization name
            country: Country code
            state: State or province
            city: City
            validity_days: Certificate validity in days
            
        Returns:
            Dictionary containing certificate and private key
        """
        try:
            # Generate private key
            private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048
            )
            
            # Create certificate
            subject = issuer = x509.Name([
                x509.NameAttribute(NameOID.COUNTRY_NAME, country),
                x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, state),
                x509.NameAttribute(NameOID.LOCALITY_NAME, city),
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, organization),
                x509.NameAttribute(NameOID.COMMON_NAME, common_name),
            ])
            
            cert = x509.CertificateBuilder().subject_name(
                subject
            ).issuer_name(
                issuer
            ).public_key(
                private_key.public_key()
            ).serial_number(
                x509.random_serial_number()
            ).not_valid_before(
                datetime.utcnow()
            ).not_valid_after(
                datetime.utcnow() + timedelta(days=validity_days)
            ).add_extension(
                x509.SubjectAlternativeName([
                    x509.DNSName(common_name),
                ]),
                critical=False,
            ).sign(private_key, hashes.SHA256())
            
            # Serialize certificate and private key
            cert_pem = cert.public_bytes(serialization.Encoding.PEM)
            private_pem = private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            )
            
            # Store for tracking
            cert_id = hashlib.sha256(cert_pem).hexdigest()[:16]
            self._generated_credentials[cert_id] = {
                "type": "ssl_certificate",
                "common_name": common_name,
                "organization": organization,
                "validity_days": validity_days,
                "generated_at": datetime.utcnow().isoformat()
            }
            
            return {
                "certificate": cert_pem.decode('utf-8'),
                "private_key": private_pem.decode('utf-8'),
                "cert_id": cert_id
            }
            
        except Exception as e:
            logger.error(f"Error generating SSL certificate: {e}")
            raise
    
    def generate_oauth2_client_secret(
        self,
        length: int = 32
    ) -> str:
        """
        Generate an OAuth2 client secret.
        
        Args:
            length: Length of the secret
            
        Returns:
            Generated OAuth2 client secret
        """
        try:
            # Generate cryptographically secure random bytes
            secret_bytes = secrets.token_bytes(length)
            
            # Convert to base64 for storage
            secret = base64.urlsafe_b64encode(secret_bytes).decode('utf-8')
            
            # Store for tracking
            self._generated_credentials[secret] = {
                "type": "oauth2_client_secret",
                "generated_at": datetime.utcnow().isoformat(),
                "length": len(secret)
            }
            
            return secret
            
        except Exception as e:
            logger.error(f"Error generating OAuth2 client secret: {e}")
            raise
    
    def generate_database_password(
        self,
        length: int = 16,
        include_special_chars: bool = True,
        exclude_chars: str = ""
    ) -> str:
        """
        Generate a secure database password.
        
        Args:
            length: Length of the password
            include_special_chars: Whether to include special characters
            exclude_chars: Characters to exclude from the password
            
        Returns:
            Generated database password
        """
        try:
            # Define character set
            chars = string.ascii_letters + string.digits
            if include_special_chars:
                chars += "!@#$%^&*()_+-=[]{}|;:,.<>?"
            
            # Remove excluded characters
            for char in exclude_chars:
                chars = chars.replace(char, '')
            
            # Ensure at least one character from each required set
            password_chars = []
            
            # Add at least one lowercase letter
            password_chars.append(secrets.choice(string.ascii_lowercase))
            
            # Add at least one uppercase letter
            password_chars.append(secrets.choice(string.ascii_uppercase))
            
            # Add at least one digit
            password_chars.append(secrets.choice(string.digits))
            
            # Add special character if required
            if include_special_chars:
                special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
                password_chars.append(secrets.choice(special_chars))
            
            # Fill the rest with random characters
            remaining_length = length - len(password_chars)
            for _ in range(remaining_length):
                password_chars.append(secrets.choice(chars))
            
            # Shuffle the password
            password_list = list(password_chars)
            secrets.SystemRandom().shuffle(password_list)
            password = ''.join(password_list)
            
            # Store for tracking
            self._generated_credentials[password] = {
                "type": "database_password",
                "generated_at": datetime.utcnow().isoformat(),
                "length": len(password),
                "has_special_chars": include_special_chars
            }
            
            return password
            
        except Exception as e:
            logger.error(f"Error generating database password: {e}")
            raise
    
    def generate_credential_by_type(
        self,
        credential_type: CredentialType,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate a credential based on its type.
        
        Args:
            credential_type: Type of credential to generate
            **kwargs: Additional arguments for specific credential types
            
        Returns:
            Generated credential data
        """
        try:
            if credential_type == CredentialType.LLM_API_KEY:
                return {
                    "value": self.generate_api_key(prefix="llm", **kwargs),
                    "type": credential_type,
                    "authentication_method": AuthenticationMethod.API_KEY
                }
            
            elif credential_type == CredentialType.GITHUB_TOKEN:
                return {
                    "value": self.generate_api_key(prefix="gh", **kwargs),
                    "type": credential_type,
                    "authentication_method": AuthenticationMethod.API_KEY
                }
            
            elif credential_type == CredentialType.DATABASE_PASSWORD:
                return {
                    "value": self.generate_database_password(**kwargs),
                    "type": credential_type,
                    "authentication_method": AuthenticationMethod.API_KEY
                }
            
            elif credential_type == CredentialType.SSH_PRIVATE_KEY:
                key_pair = self.generate_ssh_key_pair(**kwargs)
                return {
                    "value": key_pair["private_key"],
                    "public_key": key_pair["public_key"],
                    "key_id": key_pair["key_id"],
                    "type": credential_type,
                    "authentication_method": AuthenticationMethod.SSH_KEY
                }
            
            elif credential_type == CredentialType.SSL_CERTIFICATE:
                cert_data = self.generate_ssl_certificate(**kwargs)
                return {
                    "value": cert_data["certificate"],
                    "private_key": cert_data["private_key"],
                    "cert_id": cert_data["cert_id"],
                    "type": credential_type,
                    "authentication_method": AuthenticationMethod.MTLS_CERTIFICATE
                }
            
            elif credential_type == CredentialType.OAUTH2_CLIENT_SECRET:
                return {
                    "value": self.generate_oauth2_client_secret(**kwargs),
                    "type": credential_type,
                    "authentication_method": AuthenticationMethod.OAUTH2
                }
            
            else:
                raise ValueError(f"Unsupported credential type: {credential_type}")
                
        except Exception as e:
            logger.error(f"Error generating credential by type: {e}")
            raise
    
    def validate_credential_strength(
        self,
        credential: str,
        credential_type: CredentialType
    ) -> Dict[str, Any]:
        """
        Validate the strength of a generated credential.
        
        Args:
            credential: The credential to validate
            credential_type: Type of the credential
            
        Returns:
            Validation result with strength metrics
        """
        try:
            result = {
                "is_strong": True,
                "score": 0,
                "issues": [],
                "recommendations": []
            }
            
            # Basic length check
            if len(credential) < 8:
                result["is_strong"] = False
                result["issues"].append("Too short")
                result["score"] -= 20
            
            # Character diversity check
            has_lower = any(c.islower() for c in credential)
            has_upper = any(c.isupper() for c in credential)
            has_digit = any(c.isdigit() for c in credential)
            has_special = any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in credential)
            
            if has_lower:
                result["score"] += 10
            else:
                result["issues"].append("No lowercase letters")
            
            if has_upper:
                result["score"] += 10
            else:
                result["issues"].append("No uppercase letters")
            
            if has_digit:
                result["score"] += 10
            else:
                result["issues"].append("No digits")
            
            if has_special:
                result["score"] += 15
            else:
                result["issues"].append("No special characters")
            
            # Entropy check
            unique_chars = len(set(credential))
            if unique_chars < len(credential) * 0.5:
                result["score"] -= 10
                result["issues"].append("Low character diversity")
            
            # Type-specific checks
            if credential_type == CredentialType.API_KEY:
                if not credential.startswith(("orch_", "llm_", "gh_")):
                    result["recommendations"].append("Consider adding a prefix for identification")
            
            elif credential_type == CredentialType.DATABASE_PASSWORD:
                if len(credential) < 12:
                    result["recommendations"].append("Consider longer password for database")
            
            # Final score calculation
            result["score"] = max(0, min(100, result["score"]))
            
            if result["score"] < 70:
                result["is_strong"] = False
            
            return result
            
        except Exception as e:
            logger.error(f"Error validating credential strength: {e}")
            return {
                "is_strong": False,
                "score": 0,
                "issues": ["Validation error"],
                "recommendations": ["Check credential format"]
            }
    
    def get_generation_history(
        self,
        hours: int = 24
    ) -> List[Dict[str, Any]]:
        """
        Get history of generated credentials.
        
        Args:
            hours: Number of hours to look back
            
        Returns:
            List of generated credential information
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            history = []
            for credential, info in self._generated_credentials.items():
                generated_at = datetime.fromisoformat(info["generated_at"])
                if generated_at > cutoff_time:
                    history.append({
                        "credential_preview": credential[:8] + "..." if len(credential) > 8 else credential,
                        "type": info["type"],
                        "generated_at": info["generated_at"],
                        "length": info.get("length", 0)
                    })
            
            return history
            
        except Exception as e:
            logger.error(f"Error getting generation history: {e}")
            return []


# Global instance
credential_generator = CredentialGenerator() 