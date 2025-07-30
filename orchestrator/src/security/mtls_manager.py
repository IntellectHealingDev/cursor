"""
mTLS (Mutual TLS) Manager for Orchestrator AI.

This module provides secure communication between system components using
mutual TLS authentication with certificate generation and validation.
"""

import os
import json
import ssl
import socket
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
import asyncio
from loguru import logger

from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import load_pem_private_key

from ..models.security import MTLSConfig, SecurityLevel


class MTLSManager:
    """
    mTLS Manager for secure inter-component communication.
    
    Features:
    - Certificate generation and management
    - Certificate validation and verification
    - Secure connection establishment
    - Certificate rotation and renewal
    - Integration with credential management
    """
    
    def __init__(self, certs_dir: str = None, ca_cert_path: str = None):
        """
        Initialize the mTLS manager.
        
        Args:
            certs_dir: Directory to store certificates
            ca_cert_path: Path to CA certificate
        """
        self.certs_dir = Path(certs_dir or "orchestrator/security/certs")
        self.certs_dir.mkdir(parents=True, exist_ok=True)
        
        self.ca_cert_path = Path(ca_cert_path or "orchestrator/security/ca/ca.crt")
        self.ca_key_path = Path(ca_cert_path or "orchestrator/security/ca/ca.key")
        
        # Initialize CA if it doesn't exist
        if not self.ca_cert_path.exists():
            self._initialize_ca()
        
        # Load CA certificate and key
        self.ca_cert, self.ca_key = self._load_ca()
        
        # Certificate cache
        self._cert_cache: Dict[str, Tuple[x509.Certificate, rsa.RSAPrivateKey]] = {}
        self._config_cache: Dict[str, MTLSConfig] = {}
        
        # Start certificate monitoring
        asyncio.create_task(self._certificate_monitor())
        
        logger.info("mTLS Manager initialized successfully")
    
    def _initialize_ca(self):
        """Initialize Certificate Authority"""
        try:
            ca_dir = self.ca_cert_path.parent
            ca_dir.mkdir(parents=True, exist_ok=True)
            
            # Generate CA private key
            ca_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048
            )
            
            # Generate CA certificate
            ca_subject = x509.Name([
                x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
                x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "CA"),
                x509.NameAttribute(NameOID.LOCALITY_NAME, "San Francisco"),
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Orchestrator AI"),
                x509.NameAttribute(NameOID.COMMON_NAME, "Orchestrator AI CA"),
            ])
            
            ca_cert = x509.CertificateBuilder().subject_name(
                ca_subject
            ).issuer_name(
                ca_subject
            ).public_key(
                ca_key.public_key()
            ).serial_number(
                x509.random_serial_number()
            ).not_valid_before(
                datetime.utcnow()
            ).not_valid_after(
                datetime.utcnow() + timedelta(days=3650)  # 10 years
            ).add_extension(
                x509.BasicConstraints(ca=True, path_length=None),
                critical=True
            ).add_extension(
                x509.KeyUsage(
                    key_cert_sign=True,
                    crl_sign=True,
                    digital_signature=True,
                    key_encipherment=True,
                    data_encipherment=False,
                    key_agreement=False,
                    encipher_only=False,
                    decipher_only=False,
                    content_commitment=False
                ),
                critical=True
            ).sign(ca_key, hashes.SHA256())
            
            # Save CA certificate and key
            with open(self.ca_cert_path, "wb") as f:
                f.write(ca_cert.public_bytes(serialization.Encoding.PEM))
            
            with open(self.ca_key_path, "wb") as f:
                f.write(ca_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))
            
            # Set restrictive permissions
            os.chmod(self.ca_cert_path, 0o644)
            os.chmod(self.ca_key_path, 0o600)
            
            logger.info("Certificate Authority initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize CA: {e}")
            raise
    
    def _load_ca(self) -> Tuple[x509.Certificate, rsa.RSAPrivateKey]:
        """Load CA certificate and private key"""
        try:
            # Load CA certificate
            with open(self.ca_cert_path, "rb") as f:
                ca_cert = x509.load_pem_x509_certificate(f.read())
            
            # Load CA private key
            with open(self.ca_key_path, "rb") as f:
                ca_key = load_pem_private_key(f.read(), password=None)
            
            return ca_cert, ca_key
            
        except Exception as e:
            logger.error(f"Failed to load CA: {e}")
            raise
    
    async def generate_component_certificate(
        self,
        component_name: str,
        common_name: str,
        dns_names: List[str] = None,
        ip_addresses: List[str] = None,
        validity_days: int = 365
    ) -> MTLSConfig:
        """
        Generate a certificate for a system component.
        
        Args:
            component_name: Name of the component
            common_name: Common name for the certificate
            dns_names: List of DNS names for SAN
            ip_addresses: List of IP addresses for SAN
            validity_days: Certificate validity in days
            
        Returns:
            mTLS configuration for the component
        """
        try:
            # Generate private key
            private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048
            )
            
            # Create certificate subject
            subject = x509.Name([
                x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
                x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "CA"),
                x509.NameAttribute(NameOID.LOCALITY_NAME, "San Francisco"),
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Orchestrator AI"),
                x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, component_name),
                x509.NameAttribute(NameOID.COMMON_NAME, common_name),
            ])
            
            # Build certificate
            cert_builder = x509.CertificateBuilder().subject_name(
                subject
            ).issuer_name(
                self.ca_cert.subject
            ).public_key(
                private_key.public_key()
            ).serial_number(
                x509.random_serial_number()
            ).not_valid_before(
                datetime.utcnow()
            ).not_valid_after(
                datetime.utcnow() + timedelta(days=validity_days)
            ).add_extension(
                x509.BasicConstraints(ca=False, path_length=None),
                critical=True
            ).add_extension(
                x509.KeyUsage(
                    key_cert_sign=False,
                    crl_sign=False,
                    digital_signature=True,
                    key_encipherment=True,
                    data_encipherment=False,
                    key_agreement=False,
                    encipher_only=False,
                    decipher_only=False,
                    content_commitment=False
                ),
                critical=True
            ).add_extension(
                x509.ExtendedKeyUsage([
                    x509.oid.ExtendedKeyUsageOID.SERVER_AUTH,
                    x509.oid.ExtendedKeyUsageOID.CLIENT_AUTH
                ]),
                critical=False
            )
            
            # Add Subject Alternative Names if provided
            if dns_names or ip_addresses:
                san_list = []
                if dns_names:
                    san_list.extend([x509.DNSName(name) for name in dns_names])
                if ip_addresses:
                    san_list.extend([x509.IPAddress(ip) for ip in ip_addresses])
                
                cert_builder = cert_builder.add_extension(
                    x509.SubjectAlternativeName(san_list),
                    critical=False
                )
            
            # Sign certificate
            certificate = cert_builder.sign(self.ca_key, hashes.SHA256())
            
            # Save certificate and key
            cert_path = self.certs_dir / f"{component_name}.crt"
            key_path = self.certs_dir / f"{component_name}.key"
            
            with open(cert_path, "wb") as f:
                f.write(certificate.public_bytes(serialization.Encoding.PEM))
            
            with open(key_path, "wb") as f:
                f.write(private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))
            
            # Set permissions
            os.chmod(cert_path, 0o644)
            os.chmod(key_path, 0o600)
            
            # Create mTLS configuration
            mtls_config = MTLSConfig(
                component_name=component_name,
                certificate_path=str(cert_path),
                private_key_path=str(key_path),
                ca_certificate_path=str(self.ca_cert_path),
                verify_peer=True,
                allowed_peers=[],  # Will be populated based on component type
                expires_at=datetime.utcnow() + timedelta(days=validity_days)
            )
            
            # Cache certificate and configuration
            self._cert_cache[component_name] = (certificate, private_key)
            self._config_cache[component_name] = mtls_config
            
            # Save configuration
            await self._save_mtls_config(mtls_config)
            
            logger.info(f"Generated certificate for component: {component_name}")
            return mtls_config
            
        except Exception as e:
            logger.error(f"Failed to generate certificate for {component_name}: {e}")
            raise
    
    async def validate_certificate(
        self,
        certificate_data: bytes,
        component_name: str = None
    ) -> Dict[str, Any]:
        """
        Validate a certificate.
        
        Args:
            certificate_data: Certificate data in PEM format
            component_name: Expected component name
            
        Returns:
            Validation result with details
        """
        try:
            # Load certificate
            cert = x509.load_pem_x509_certificate(certificate_data)
            
            # Validate against CA
            try:
                self.ca_cert.public_key().verify(
                    cert.signature,
                    cert.tbs_certificate_bytes,
                    padding.PKCS1v15(),
                    cert.signature_hash_algorithm
                )
                ca_valid = True
            except Exception:
                ca_valid = False
            
            # Check expiration
            now = datetime.utcnow()
            is_expired = cert.not_valid_after < now
            expires_soon = cert.not_valid_after < now + timedelta(days=30)
            
            # Check component name if provided
            component_valid = True
            if component_name:
                try:
                    cn = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value
                    component_valid = component_name in cn
                except IndexError:
                    component_valid = False
            
            # Check key usage
            try:
                key_usage = cert.extensions.get_extension_for_oid(x509.oid.ExtensionOID.KEY_USAGE)
                has_digital_signature = key_usage.value.digital_signature
                has_key_encipherment = key_usage.value.key_encipherment
            except x509.extensions.ExtensionNotFound:
                has_digital_signature = False
                has_key_encipherment = False
            
            result = {
                "valid": ca_valid and not is_expired and component_valid,
                "ca_valid": ca_valid,
                "not_expired": not is_expired,
                "expires_soon": expires_soon,
                "component_valid": component_valid,
                "has_digital_signature": has_digital_signature,
                "has_key_encipherment": has_key_encipherment,
                "serial_number": cert.serial_number,
                "subject": str(cert.subject),
                "issuer": str(cert.issuer),
                "not_valid_before": cert.not_valid_before,
                "not_valid_after": cert.not_valid_after,
                "fingerprint": cert.fingerprint(hashes.SHA256()).hex()
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Certificate validation failed: {e}")
            return {
                "valid": False,
                "error": str(e)
            }
    
    def create_ssl_context(
        self,
        component_name: str,
        verify_peer: bool = True
    ) -> ssl.SSLContext:
        """
        Create SSL context for a component.
        
        Args:
            component_name: Name of the component
            verify_peer: Whether to verify peer certificates
            
        Returns:
            Configured SSL context
        """
        try:
            # Get component configuration
            config = self._config_cache.get(component_name)
            if not config:
                raise ValueError(f"No mTLS configuration found for component: {component_name}")
            
            # Create SSL context
            context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
            
            # Load certificate and private key
            context.load_cert_chain(config.certificate_path, config.private_key_path)
            
            # Load CA certificate
            context.load_verify_locations(config.ca_certificate_path)
            
            # Configure verification
            if verify_peer:
                context.verify_mode = ssl.CERT_REQUIRED
                context.check_hostname = False  # We'll do custom hostname checking
            else:
                context.verify_mode = ssl.CERT_NONE
            
            # Set cipher suite
            context.set_ciphers('ECDHE-RSA-AES256-GCM-SHA384:ECDHE-RSA-AES128-GCM-SHA256')
            
            # Set minimum TLS version
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            
            return context
            
        except Exception as e:
            logger.error(f"Failed to create SSL context for {component_name}: {e}")
            raise
    
    async def verify_peer_certificate(
        self,
        cert: x509.Certificate,
        component_name: str
    ) -> bool:
        """
        Verify a peer certificate.
        
        Args:
            cert: Peer certificate
            component_name: Expected component name
            
        Returns:
            True if certificate is valid for this peer
        """
        try:
            # Get component configuration
            config = self._config_cache.get(component_name)
            if not config:
                return False
            
            # Check if peer is in allowed list
            if config.allowed_peers:
                try:
                    cn = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)[0].value
                    if cn not in config.allowed_peers:
                        return False
                except IndexError:
                    return False
            
            # Validate certificate
            validation_result = await self.validate_certificate(
                cert.public_bytes(serialization.Encoding.PEM),
                component_name
            )
            
            return validation_result.get("valid", False)
            
        except Exception as e:
            logger.error(f"Peer certificate verification failed: {e}")
            return False
    
    async def rotate_certificate(
        self,
        component_name: str,
        validity_days: int = 365
    ) -> MTLSConfig:
        """
        Rotate a component's certificate.
        
        Args:
            component_name: Name of the component
            validity_days: New certificate validity in days
            
        Returns:
            New mTLS configuration
        """
        try:
            # Get current configuration
            current_config = self._config_cache.get(component_name)
            if not current_config:
                raise ValueError(f"No configuration found for component: {component_name}")
            
            # Generate new certificate
            new_config = await self.generate_component_certificate(
                component_name=component_name,
                common_name=f"{component_name}.orchestrator.ai",
                validity_days=validity_days
            )
            
            # Copy allowed peers from old configuration
            new_config.allowed_peers = current_config.allowed_peers
            
            # Save new configuration
            await self._save_mtls_config(new_config)
            
            # Update cache
            self._config_cache[component_name] = new_config
            
            logger.info(f"Rotated certificate for component: {component_name}")
            return new_config
            
        except Exception as e:
            logger.error(f"Failed to rotate certificate for {component_name}: {e}")
            raise
    
    async def _save_mtls_config(self, config: MTLSConfig):
        """Save mTLS configuration to file"""
        try:
            config_path = self.certs_dir / f"{config.component_name}_config.json"
            
            config_dict = config.dict()
            config_dict["expires_at"] = config.expires_at.isoformat() if config.expires_at else None
            config_dict["created_at"] = config.created_at.isoformat()
            
            with open(config_path, 'w') as f:
                json.dump(config_dict, f, indent=2)
            
            # Set restrictive permissions
            os.chmod(config_path, 0o600)
            
        except Exception as e:
            logger.error(f"Failed to save mTLS config for {config.component_name}: {e}")
            raise
    
    async def _load_mtls_config(self, component_name: str) -> Optional[MTLSConfig]:
        """Load mTLS configuration from file"""
        try:
            config_path = self.certs_dir / f"{component_name}_config.json"
            
            if not config_path.exists():
                return None
            
            with open(config_path, 'r') as f:
                config_dict = json.load(f)
            
            # Parse datetime fields
            if config_dict.get("expires_at"):
                config_dict["expires_at"] = datetime.fromisoformat(config_dict["expires_at"])
            if config_dict.get("created_at"):
                config_dict["created_at"] = datetime.fromisoformat(config_dict["created_at"])
            
            return MTLSConfig(**config_dict)
            
        except Exception as e:
            logger.error(f"Failed to load mTLS config for {component_name}: {e}")
            return None
    
    async def _certificate_monitor(self):
        """Monitor certificates for expiration and rotation needs"""
        while True:
            try:
                await asyncio.sleep(3600)  # Check every hour
                
                for component_name, config in self._config_cache.items():
                    if config.expires_at and config.expires_at < datetime.utcnow() + timedelta(days=30):
                        logger.warning(f"Certificate for {component_name} expires soon: {config.expires_at}")
                        
                        # TODO: Trigger automatic rotation
                        
            except Exception as e:
                logger.error(f"Error in certificate monitor: {e}")
    
    def get_component_config(self, component_name: str) -> Optional[MTLSConfig]:
        """Get mTLS configuration for a component"""
        return self._config_cache.get(component_name)
    
    def list_components(self) -> List[str]:
        """List all components with mTLS configurations"""
        return list(self._config_cache.keys())
    
    async def export_certificate_summary(self) -> Dict[str, Any]:
        """Export a summary of all certificates"""
        try:
            summary = {
                "total_components": len(self._config_cache),
                "expired_certificates": 0,
                "expiring_soon": 0,
                "components": {}
            }
            
            now = datetime.utcnow()
            
            for component_name, config in self._config_cache.items():
                is_expired = config.expires_at and config.expires_at < now
                expires_soon = config.expires_at and config.expires_at < now + timedelta(days=30)
                
                if is_expired:
                    summary["expired_certificates"] += 1
                if expires_soon:
                    summary["expiring_soon"] += 1
                
                summary["components"][component_name] = {
                    "certificate_path": config.certificate_path,
                    "private_key_path": config.private_key_path,
                    "ca_certificate_path": config.ca_certificate_path,
                    "verify_peer": config.verify_peer,
                    "allowed_peers": config.allowed_peers,
                    "created_at": config.created_at.isoformat(),
                    "expires_at": config.expires_at.isoformat() if config.expires_at else None,
                    "is_active": config.is_active,
                    "is_expired": is_expired,
                    "expires_soon": expires_soon
                }
            
            return summary
            
        except Exception as e:
            logger.error(f"Failed to export certificate summary: {e}")
            return {}


# Global mTLS manager instance
mtls_manager = MTLSManager() 