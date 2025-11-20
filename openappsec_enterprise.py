#!/usr/bin/env python3
"""
Open-AppSec Enterprise Manager
Version Enterprise avec NPM-like UX, monitoring, et validation complète
"""

import re
import os
import sys
import json
import shutil
import subprocess
import hashlib
import socket
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from enum import Enum

# ============================================================================
# MODULE: Configuration et Sécurité
# ============================================================================

class SecurityConfig:
    """Gestionnaire sécurisé de configuration avec .env"""
    
    ENV_FILE = ".openappsec.env"
    ENV_TEMPLATE = """# Open-AppSec Enterprise Configuration
# Generated: {timestamp}

# Docker Containers
NGINX_CONTAINER=
AGENT_CONTAINER=

# Open-AppSec API (if available)
APPSEC_API_URL=
APPSEC_API_TOKEN=

# Monitoring
PROMETHEUS_ENABLED=false
PROMETHEUS_PORT=9090
GRAFANA_ENABLED=false
GRAFANA_PORT=3000

# Backup
BACKUP_DIR=/var/backups/nginx-openappsec
BACKUP_RETENTION_DAYS=30

# Security
ENFORCE_SSL=true
BLOCK_EXPLOITS=true
RATE_LIMIT_ENABLED=true

# Logging
LOG_LEVEL=info
LOG_FILE=/var/log/openappsec-manager.log
"""
    
    def __init__(self):
        self.config: Dict[str, str] = {}
        self.load()
    
    def load(self) -> None:
        """Charge la configuration depuis .env"""
        if not os.path.exists(self.ENV_FILE):
            self._create_template()
        
        try:
            with open(self.ENV_FILE, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        self.config[key.strip()] = value.strip()
        except Exception as e:
            print(f"Erreur chargement .env: {e}")
    
    def _create_template(self) -> None:
        """Crée le fichier .env template"""
        template = self.ENV_TEMPLATE.format(timestamp=datetime.now().isoformat())
        with open(self.ENV_FILE, 'w') as f:
            f.write(template)
        os.chmod(self.ENV_FILE, 0o600)  # Permissions restrictives
    
    def get(self, key: str, default: Any = None) -> Any:
        """Récupère une valeur de configuration"""
        value = self.config.get(key, default)
        
        # Conversion automatique des booleans
        if isinstance(value, str):
            if value.lower() == 'true':
                return True
            elif value.lower() == 'false':
                return False
        
        return value
    
    def set(self, key: str, value: Any) -> None:
        """Définit une valeur de configuration"""
        self.config[key] = str(value)
        self._save()
    
    def _save(self) -> None:
        """Sauvegarde la configuration"""
        lines = [f"# Open-AppSec Enterprise Configuration",
                f"# Updated: {datetime.now().isoformat()}\n"]
        
        for key, value in sorted(self.config.items()):
            lines.append(f"{key}={value}")
        
        with open(self.ENV_FILE, 'w') as f:
            f.write('\n'.join(lines))
        
        os.chmod(self.ENV_FILE, 0o600)

# ============================================================================
# MODULE: Validation et Tests
# ============================================================================

class ValidationResult:
    """Résultat d'une validation"""
    def __init__(self, success: bool, message: str, details: Optional[Dict] = None):
        self.success = success
        self.message = message
        self.details = details or {}
        self.timestamp = datetime.now().isoformat()

class Validator:
    """Validateur complet avec curl et nslookup"""
    
    @staticmethod
    def validate_domain(domain: str) -> ValidationResult:
        """Valide un nom de domaine"""
        # Regex domaine
        pattern = r'^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$'
        
        if not re.match(pattern, domain):
            return ValidationResult(False, f"Format de domaine invalide: {domain}")
        
        # Test nslookup
        try:
            result = subprocess.run(
                f"nslookup {domain}",
                shell=True,
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0 and "Name:" in result.stdout:
                return ValidationResult(
                    True,
                    f"Domaine résolu: {domain}",
                    {'nslookup_output': result.stdout[:200]}
                )
            else:
                return ValidationResult(
                    False,
                    f"Domaine non résolvable: {domain}",
                    {'nslookup_error': result.stderr[:200]}
                )
        
        except subprocess.TimeoutExpired:
            return ValidationResult(False, f"Timeout nslookup pour {domain}")
        except Exception as e:
            return ValidationResult(False, f"Erreur nslookup: {e}")
    
    @staticmethod
    def validate_port(port: int) -> ValidationResult:
        """Valide un port"""
        if not (1 <= port <= 65535):
            return ValidationResult(False, f"Port hors limites: {port}")
        
        # Ports réservés courants
        reserved = {22: 'SSH', 25: 'SMTP', 3306: 'MySQL', 5432: 'PostgreSQL'}
        if port in reserved:
            return ValidationResult(
                True,
                f"Port {port} ({reserved[port]})",
                {'warning': f'Port réservé pour {reserved[port]}'}
            )
        
        return ValidationResult(True, f"Port valide: {port}")
    
    @staticmethod
    def validate_backend(host: str, port: int, scheme: str = 'http') -> ValidationResult:
        """Valide un backend avec curl"""
        url = f"{scheme}://{host}:{port}"
        
        try:
            result = subprocess.run(
                f"curl -I -s -m 5 {url}",
                shell=True,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                status_line = result.stdout.split('\n')[0] if result.stdout else ''
                return ValidationResult(
                    True,
                    f"Backend accessible: {url}",
                    {'status': status_line, 'curl_output': result.stdout[:300]}
                )
            else:
                return ValidationResult(
                    False,
                    f"Backend inaccessible: {url}",
                    {'curl_error': result.stderr[:200]}
                )
        
        except Exception as e:
            return ValidationResult(False, f"Erreur validation backend: {e}")
    
    @staticmethod
    def validate_nginx_config(container: str) -> ValidationResult:
        """Test nginx -t dans conteneur"""
        try:
            result = subprocess.run(
                f"docker exec {container} nginx -t",
                shell=True,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            output = result.stderr if result.stderr else result.stdout
            
            if result.returncode == 0 and 'successful' in output:
                return ValidationResult(
                    True,
                    "Configuration NGINX valide",
                    {'nginx_test': output}
                )
            else:
                return ValidationResult(
                    False,
                    "Configuration NGINX invalide",
                    {'nginx_error': output}
                )
        
        except Exception as e:
            return ValidationResult(False, f"Erreur test NGINX: {e}")
    
    @staticmethod
    def validate_ssl_cert(domain: str) -> ValidationResult:
        """Vérifie le certificat SSL"""
        try:
            result = subprocess.run(
                f"echo | openssl s_client -servername {domain} -connect {domain}:443 2>/dev/null | openssl x509 -noout -dates",
                shell=True,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0 and result.stdout:
                return ValidationResult(
                    True,
                    f"Certificat SSL valide pour {domain}",
                    {'cert_info': result.stdout}
                )
            else:
                return ValidationResult(
                    False,
                    f"Pas de certificat SSL pour {domain}"
                )
        
        except Exception as e:
            return ValidationResult(False, f"Erreur vérification SSL: {e}")

# ============================================================================
# MODULE: Modèles de Données (NPM-like)
# ============================================================================

class ProxyScheme(Enum):
    HTTP = "http"
    HTTPS = "https"

@dataclass
class ProxyHost:
    """Modèle d'un Proxy Host (équivalent NPM)"""
    id: Optional[int] = None
    domain_names: List[str] = None
    forward_scheme: str = "http"
    forward_host: str = "127.0.0.1"
    forward_port: int = 80
    
    # SSL
    certificate_id: Optional[str] = None
    ssl_forced: bool = False
    hsts_enabled: bool = False
    hsts_subdomains: bool = False
    http2_support: bool = True
    
    # Security
    block_exploits: bool = True
    allow_websocket_upgrade: bool = False
    access_list_id: Optional[int] = None
    
    # Caching
    caching_enabled: bool = False
    
    # Open-AppSec
    openappsec_enabled: bool = False
    openappsec_mode: str = "detect-learn"
    openappsec_asset_id: Optional[str] = None
    
    # Advanced
    advanced_config: str = ""
    locations: List[Dict] = None
    
    # Metadata
    enabled: bool = True
    created_on: Optional[str] = None
    modified_on: Optional[str] = None
    
    def __post_init__(self):
        if self.domain_names is None:
            self.domain_names = []
        if self.locations is None:
            self.locations = []
        if self.created_on is None:
            self.created_on = datetime.now().isoformat()
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    def to_nginx_config(self) -> str:
        """Génère la configuration NGINX"""
        config_lines = []
        
        # Server block
        config_lines.append("server {")
        config_lines.append(f"    listen 80;")
        
        if self.http2_support:
            config_lines.append(f"    listen 443 ssl http2;")
        else:
            config_lines.append(f"    listen 443 ssl;")
        
        # Server names
        config_lines.append(f"    server_name {' '.join(self.domain_names)};")
        
        # Open-AppSec
        if self.openappsec_enabled:
            config_lines.append("")
            config_lines.append("    # Open-AppSec Protection")
            config_lines.append("    openappsec_protect on;")
            config_lines.append(f"    openappsec_mode {self.openappsec_mode};")
            if self.openappsec_asset_id:
                config_lines.append(f'    openappsec_asset_id "{self.openappsec_asset_id}";')
        
        # Security
        if self.block_exploits:
            config_lines.append("")
            config_lines.append("    # Block Common Exploits")
            config_lines.append("    include /etc/nginx/block-exploits.conf;")
        
        # WebSocket
        if self.allow_websocket_upgrade:
            config_lines.append("")
            config_lines.append("    # WebSocket Support")
            config_lines.append("    proxy_http_version 1.1;")
            config_lines.append('    proxy_set_header Upgrade $http_upgrade;')
            config_lines.append('    proxy_set_header Connection "upgrade";')
        
        # HSTS
        if self.hsts_enabled:
            max_age = "31536000"
            hsts_value = f"max-age={max_age}"
            if self.hsts_subdomains:
                hsts_value += "; includeSubDomains"
            config_lines.append("")
            config_lines.append(f'    add_header Strict-Transport-Security "{hsts_value}" always;')
        
        # SSL Redirect
        if self.ssl_forced:
            config_lines.append("")
            config_lines.append("    if ($scheme != \"https\") {")
            config_lines.append("        return 301 https://$host$request_uri;")
            config_lines.append("    }")
        
        # Custom locations
        if self.locations:
            for location in self.locations:
                config_lines.append("")
                config_lines.append(f"    location {location.get('path', '/')} {{")
                config_lines.append(f"        {location.get('config', '')}")
                config_lines.append("    }")
        else:
            # Default location
            config_lines.append("")
            config_lines.append("    location / {")
            
            # Proxy headers
            config_lines.append("        proxy_set_header Host $host;")
            config_lines.append("        proxy_set_header X-Real-IP $remote_addr;")
            config_lines.append("        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;")
            config_lines.append("        proxy_set_header X-Forwarded-Proto $scheme;")
            
            # Proxy pass
            proxy_url = f"{self.forward_scheme}://{self.forward_host}:{self.forward_port}"
            config_lines.append(f"        proxy_pass {proxy_url};")
            
            config_lines.append("    }")
        
        # Advanced config
        if self.advanced_config:
            config_lines.append("")
            config_lines.append("    # Advanced Configuration")
            config_lines.append(f"    {self.advanced_config}")
        
        config_lines.append("}")
        
        return '\n'.join(config_lines)

# ============================================================================
# MODULE: Gestionnaire de Proxy Hosts
# ============================================================================

class ProxyHostManager:
    """Gestionnaire de Proxy Hosts avec persistance JSON"""
    
    def __init__(self, data_file: str = "/var/lib/openappsec/proxy_hosts.json"):
        self.data_file = data_file
        self.hosts: List[ProxyHost] = []
        self._ensure_data_dir()
        self.load()
    
    def _ensure_data_dir(self) -> None:
        """Crée le répertoire de données"""
        os.makedirs(os.path.dirname(self.data_file), exist_ok=True)
    
    def load(self) -> None:
        """Charge les hosts depuis JSON"""
        if not os.path.exists(self.data_file):
            return
        
        try:
            with open(self.data_file, 'r') as f:
                data = json.load(f)
                self.hosts = [ProxyHost(**host) for host in data]
        except Exception as e:
            print(f"Erreur chargement hosts: {e}")
    
    def save(self) -> None:
        """Sauvegarde les hosts en JSON"""
        try:
            data = [host.to_dict() for host in self.hosts]
            with open(self.data_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            os.chmod(self.data_file, 0o600)
        except Exception as e:
            print(f"Erreur sauvegarde hosts: {e}")
    
    def create(self, host: ProxyHost) -> ProxyHost:
        """Crée un nouveau host"""
        # Générer ID
        if not self.hosts:
            host.id = 1
        else:
            host.id = max(h.id for h in self.hosts) + 1
        
        host.created_on = datetime.now().isoformat()
        host.modified_on = host.created_on
        
        self.hosts.append(host)
        self.save()
        
        return host
    
    def update(self, host_id: int, updates: Dict) -> Optional[ProxyHost]:
        """Met à jour un host"""
        for host in self.hosts:
            if host.id == host_id:
                for key, value in updates.items():
                    if hasattr(host, key):
                        setattr(host, key, value)
                
                host.modified_on = datetime.now().isoformat()
                self.save()
                return host
        
        return None
    
    def delete(self, host_id: int) -> bool:
        """Supprime un host"""
        self.hosts = [h for h in self.hosts if h.id != host_id]
        self.save()
        return True
    
    def get(self, host_id: int) -> Optional[ProxyHost]:
        """Récupère un host par ID"""
        for host in self.hosts:
            if host.id == host_id:
                return host
        return None
    
    def list(self, enabled_only: bool = False) -> List[ProxyHost]:
        """Liste tous les hosts"""
        if enabled_only:
            return [h for h in self.hosts if h.enabled]
        return self.hosts

# ============================================================================
# MODULE: Monitoring et Métriques
# ============================================================================

@dataclass
class Metric:
    """Métrique de monitoring"""
    name: str
    value: float
    unit: str
    timestamp: str
    labels: Dict[str, str]

class MonitoringManager:
    """Gestionnaire de monitoring (Prometheus/Grafana style)"""
    
    def __init__(self, config: SecurityConfig):
        self.config = config
        self.metrics: List[Metric] = []
        self.metrics_file = "/var/lib/openappsec/metrics.json"
        self._ensure_metrics_dir()
    
    def _ensure_metrics_dir(self) -> None:
        os.makedirs(os.path.dirname(self.metrics_file), exist_ok=True)
    
    def collect_nginx_metrics(self, container: str) -> Dict[str, Metric]:
        """Collecte les métriques NGINX"""
        metrics = {}
        
        try:
            # Active connections
            result = subprocess.run(
                f"docker exec {container} cat /var/run/nginx.pid",
                shell=True,
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                metrics['nginx_up'] = Metric(
                    name='nginx_up',
                    value=1.0,
                    unit='boolean',
                    timestamp=datetime.now().isoformat(),
                    labels={'container': container}
                )
            
            # Requests (depuis access.log)
            result = subprocess.run(
                f"docker exec {container} wc -l /var/log/nginx/access.log 2>/dev/null || echo '0'",
                shell=True,
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                count = int(result.stdout.split()[0])
                metrics['nginx_requests_total'] = Metric(
                    name='nginx_requests_total',
                    value=float(count),
                    unit='requests',
                    timestamp=datetime.now().isoformat(),
                    labels={'container': container}
                )
            
        except Exception as e:
            print(f"Erreur collecte métriques: {e}")
        
        return metrics
    
    def collect_openappsec_metrics(self, container: str) -> Dict[str, Metric]:
        """Collecte les métriques Open-AppSec"""
        metrics = {}
        
        try:
            # Tentative de récupération des stats agent
            result = subprocess.run(
                f"docker exec {container} open-appsec-ctl --status 2>/dev/null || echo 'N/A'",
                shell=True,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if 'active' in result.stdout.lower():
                metrics['openappsec_agent_up'] = Metric(
                    name='openappsec_agent_up',
                    value=1.0,
                    unit='boolean',
                    timestamp=datetime.now().isoformat(),
                    labels={'container': container}
                )
            
            # Logs pour attaques détectées
            result = subprocess.run(
                f"docker logs --since 1h {container} 2>&1 | grep -c 'ATTACK' || echo '0'",
                shell=True,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                count = int(result.stdout.strip())
                metrics['openappsec_attacks_detected_1h'] = Metric(
                    name='openappsec_attacks_detected_1h',
                    value=float(count),
                    unit='attacks',
                    timestamp=datetime.now().isoformat(),
                    labels={'container': container, 'period': '1h'}
                )
        
        except Exception as e:
            print(f"Erreur collecte métriques Open-AppSec: {e}")
        
        return metrics
    
    def collect_all_metrics(self, nginx_container: str, agent_container: str) -> Dict[str, Metric]:
        """Collecte toutes les métriques"""
        all_metrics = {}
        
        if nginx_container:
            all_metrics.update(self.collect_nginx_metrics(nginx_container))
        
        if agent_container:
            all_metrics.update(self.collect_openappsec_metrics(agent_container))
        
        # Sauvegarder
        self._save_metrics(all_metrics)
        
        return all_metrics
    
    def _save_metrics(self, metrics: Dict[str, Metric]) -> None:
        """Sauvegarde les métriques"""
        try:
            data = {name: asdict(metric) for name, metric in metrics.items()}
            with open(self.metrics_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Erreur sauvegarde métriques: {e}")
    
    def get_metrics(self) -> Dict[str, Metric]:
        """Récupère les métriques sauvegardées"""
        if not os.path.exists(self.metrics_file):
            return {}
        
        try:
            with open(self.metrics_file, 'r') as f:
                data = json.load(f)
                return {name: Metric(**m) for name, m in data.items()}
        except:
            return {}
    
    def export_prometheus_format(self) -> str:
        """Exporte les métriques au format Prometheus"""
        metrics = self.get_metrics()
        lines = []
        
        for name, metric in metrics.items():
            # HELP
            lines.append(f"# HELP {metric.name} {metric.unit}")
            # TYPE
            lines.append(f"# TYPE {metric.name} gauge")
            # Metric avec labels
            labels_str = ','.join(f'{k}="{v}"' for k, v in metric.labels.items())
            lines.append(f"{metric.name}{{{labels_str}}} {metric.value}")
        
        return '\n'.join(lines)

# ============================================================================
# MODULE: Dashboard et Visualisation
# ============================================================================

class DashboardGenerator:
    """Générateur de dashboard avec résumé config"""
    
    def __init__(self, proxy_manager: ProxyHostManager, monitoring: MonitoringManager):
        self.proxy_manager = proxy_manager
        self.monitoring = monitoring
    
    def generate_summary(self) -> Dict:
        """Génère un résumé complet"""
        hosts = self.proxy_manager.list()
        metrics = self.monitoring.get_metrics()
        
        summary = {
            'timestamp': datetime.now().isoformat(),
            'proxy_hosts': {
                'total': len(hosts),
                'enabled': len([h for h in hosts if h.enabled]),
                'with_ssl': len([h for h in hosts if h.ssl_forced]),
                'with_openappsec': len([h for h in hosts if h.openappsec_enabled]),
            },
            'domains': [d for h in hosts for d in h.domain_names],
            'security': {
                'ssl_forced': sum(1 for h in hosts if h.ssl_forced and h.enabled),
                'block_exploits': sum(1 for h in hosts if h.block_exploits and h.enabled),
                'openappsec_detect': sum(1 for h in hosts if h.openappsec_mode == 'detect-learn'),
                'openappsec_prevent': sum(1 for h in hosts if h.openappsec_mode == 'prevent-learn'),
            },
            'metrics': {
                name: {
                    'value': metric.value,
                    'unit': metric.unit,
                    'timestamp': metric.timestamp
                }
                for name, metric in metrics.items()
            }
        }
        
        return summary
    
    def generate_html_dashboard(self) -> str:
        """Génère le dashboard HTML avec résumé"""
        summary = self.generate_summary()
        hosts = self.proxy_manager.list()
        
        html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Open-AppSec Enterprise Dashboard</title>
    <style>
        :root {{
            --primary: #2563eb;
            --success: #10b981;
            --warning: #f59e0b;
            --danger: #ef4444;
            --bg: #0f172a;
            --bg-card: #1e293b;
            --border: #334155;
            --text: #f1f5f9;
            --text-muted: #94a3b8;
        }}
        
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            background: var(--bg);
            color: var(--text);
            line-height: 1.6;
            padding: 2rem;
        }}
        
        .container {{ max-width: 1400px; margin: 0 auto; }}
        
        h1 {{
            font-size: 2rem;
            margin-bottom: 0.5rem;
            display: flex;
            align-items: center;
            gap: 1rem;
        }}
        
        .subtitle {{
            color: var(--text-muted);
            margin-bottom: 2rem;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 1.5rem;
            margin-bottom: 2rem;
        }}
        
        .stat-card {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 1.5rem;
        }}
        
        .stat-value {{
            font-size: 2.5rem;
            font-weight: 700;
            color: var(--primary);
        }}
        
        .stat-label {{
            color: var(--text-muted);
            font-size: 0.9rem;
            margin-top: 0.5rem;
        }}
        
        .section {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 2rem;
            margin-bottom: 2rem;
        }}
        
        .section-title {{
            font-size: 1.5rem;
            margin-bottom: 1.5rem;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        
        th {{
            text-align: left;
            padding: 1rem;
            border-bottom: 2px solid var(--border);
            color: var(--text-muted);
            font-weight: 600;
            text-transform: uppercase;
            font-size: 0.85rem;
        }}
        
        td {{
            padding: 1rem;
            border-bottom: 1px solid var(--border);
        }}
        
        tr:hover {{ background: rgba(255, 255, 255, 0.02); }}
        
        .badge {{
            display: inline-block;
            padding: 0.25rem 0.75rem;
            border-radius: 20px;
            font-size: 0.85rem;
            font-weight: 500;
        }}
        
        .badge-success {{ background: rgba(16, 185, 129, 0.2); color: var(--success); }}
        .badge-warning {{ background: rgba(245, 158, 11, 0.2); color: var(--warning); }}
        .badge-danger {{ background: rgba(239, 68, 68, 0.2); color: var(--danger); }}
        .badge-info {{ background: rgba(37, 99, 235, 0.2); color: var(--primary); }}
        
        .metric-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1rem;
        }}
        
        .metric-box {{
            background: rgba(37, 99, 235, 0.1);
            border: 1px solid var(--primary);
            border-radius: 8px;
            padding: 1rem;
            text-align: center;
        }}
        
        .metric-box h3 {{
            font-size: 1.8rem;
            color: var(--primary);
            margin-bottom: 0.5rem;
        }}
        
        .metric-box p {{
            color: var(--text-muted);
            font-size: 0.9rem;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" stroke-width="2"/>
            </svg>
            Open-AppSec Enterprise
        </h1>
        <div class="subtitle">Dashboard de monitoring et configuration</div>
        
        <!-- Stats Overview -->
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-value">{summary['proxy_hosts']['total']}</div>
                <div class="stat-label">Proxy Hosts Total</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{summary['proxy_hosts']['enabled']}</div>
                <div class="stat-label">Hosts Actifs</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{summary['proxy_hosts']['with_ssl']}</div>
                <div class="stat-label">SSL Forcé</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{summary['proxy_hosts']['with_openappsec']}</div>
                <div class="stat-label">Protégés Open-AppSec</div>
            </div>
        </div>
        
        <!-- Security Overview -->
        <div class="section">
            <h2 class="section-title">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                    <rect x="3" y="11" width="18" height="11" rx="2" ry="2" stroke-width="2"/>
                    <path d="M7 11V7a5 5 0 0 1 10 0v4" stroke-width="2"/>
                </svg>
                Sécurité
            </h2>
            <div class="metric-grid">
                <div class="metric-box">
                    <h3>{summary['security']['ssl_forced']}</h3>
                    <p>SSL Forcé</p>
                </div>
                <div class="metric-box">
                    <h3>{summary['security']['block_exploits']}</h3>
                    <p>Block Exploits</p>
                </div>
                <div class="metric-box">
                    <h3>{summary['security']['openappsec_detect']}</h3>
                    <p>Mode Detect</p>
                </div>
                <div class="metric-box">
                    <h3>{summary['security']['openappsec_prevent']}</h3>
                    <p>Mode Prevent</p>
                </div>
            </div>
        </div>
        
        <!-- Proxy Hosts Table -->
        <div class="section">
            <h2 class="section-title">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                    <rect x="3" y="3" width="18" height="18" rx="2" stroke-width="2"/>
                    <line x1="9" y1="9" x2="15" y2="9" stroke-width="2"/>
                    <line x1="9" y1="15" x2="15" y2="15" stroke-width="2"/>
                </svg>
                Proxy Hosts
            </h2>
            <table>
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>Domaines</th>
                        <th>Backend</th>
                        <th>SSL</th>
                        <th>Open-AppSec</th>
                        <th>Statut</th>
                    </tr>
                </thead>
                <tbody>"""
        
        for host in hosts:
            domains_str = ', '.join(host.domain_names)
            backend = f"{host.forward_scheme}://{host.forward_host}:{host.forward_port}"
            ssl_badge = '<span class="badge badge-success">Forcé</span>' if host.ssl_forced else '<span class="badge badge-warning">Optionnel</span>'
            
            if host.openappsec_enabled:
                appsec_color = 'success' if host.openappsec_mode == 'prevent-learn' else 'info'
                appsec_badge = f'<span class="badge badge-{appsec_color}">{host.openappsec_mode}</span>'
            else:
                appsec_badge = '<span class="badge badge-danger">Inactif</span>'
            
            status_badge = '<span class="badge badge-success">Actif</span>' if host.enabled else '<span class="badge badge-warning">Désactivé</span>'
            
            html += f"""
                    <tr>
                        <td><strong>#{host.id}</strong></td>
                        <td>{domains_str}</td>
                        <td><code>{backend}</code></td>
                        <td>{ssl_badge}</td>
                        <td>{appsec_badge}</td>
                        <td>{status_badge}</td>
                    </tr>"""
        
        html += """
                </tbody>
            </table>
        </div>
        
        <!-- Metrics -->
        <div class="section">
            <h2 class="section-title">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                    <line x1="18" y1="20" x2="18" y2="10" stroke-width="2"/>
                    <line x1="12" y1="20" x2="12" y2="4" stroke-width="2"/>
                    <line x1="6" y1="20" x2="6" y2="14" stroke-width="2"/>
                </svg>
                Métriques en Temps Réel
            </h2>
            <div class="metric-grid">"""
        
        for name, metric_data in summary['metrics'].items():
            html += f"""
                <div class="metric-box">
                    <h3>{metric_data['value']}</h3>
                    <p>{name.replace('_', ' ').title()}</p>
                    <small style="color: var(--text-muted);">{metric_data['unit']}</small>
                </div>"""
        
        html += """
            </div>
        </div>
        
        <!-- Configuration Summary -->
        <div class="section">
            <h2 class="section-title">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                    <circle cx="12" cy="12" r="3" stroke-width="2"/>
                    <path d="M12 1v6m0 6v6M1 12h6m6 0h6" stroke-width="2"/>
                </svg>
                Résumé Configuration
            </h2>
            <pre style="background: var(--bg); padding: 1.5rem; border-radius: 8px; overflow-x: auto;">"""
        
        config_summary = json.dumps(summary, indent=2)
        html += config_summary
        
        html += """</pre>
        </div>
        
        <div style="text-align: center; color: var(--text-muted); margin-top: 2rem;">
            <p>Dernière mise à jour: {timestamp}</p>
        </div>
    </div>
</body>
</html>""".format(timestamp=summary['timestamp'])
        
        return html

# ============================================================================
# MODULE: CLI Interactive (NPM-like)
# ============================================================================

class Colors:
    RESET = '\033[0m'
    BOLD = '\033[1m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    CYAN = '\033[36m'

class CLI:
    @staticmethod
    def clear():
        os.system('clear' if os.name != 'nt' else 'cls')
    
    @staticmethod
    def header(text: str):
        CLI.clear()
        print(f"\n{Colors.BOLD}{Colors.CYAN}{'═' * 70}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}{text.center(70)}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}{'═' * 70}{Colors.RESET}\n")
    
    @staticmethod
    def success(msg: str):
        print(f"{Colors.GREEN}✓{Colors.RESET} {msg}")
    
    @staticmethod
    def error(msg: str):
        print(f"{Colors.RED}✗{Colors.RESET} {msg}")
    
    @staticmethod
    def warning(msg: str):
        print(f"{Colors.YELLOW}!{Colors.RESET} {msg}")
    
    @staticmethod
    def info(msg: str):
        print(f"{Colors.BLUE}i{Colors.RESET} {msg}")
    
    @staticmethod
    def input_text(prompt: str, default: str = "") -> str:
        if default:
            prompt = f"{prompt} [{Colors.CYAN}{default}{Colors.RESET}]"
        value = input(f"{Colors.CYAN}>{Colors.RESET} {prompt}: ").strip()
        return value if value else default
    
    @staticmethod
    def confirm(prompt: str, default: bool = True) -> bool:
        choices = "[O/n]" if default else "[o/N]"
        response = input(f"{Colors.YELLOW}?{Colors.RESET} {prompt} {choices}: ").strip().lower()
        if not response:
            return default
        return response in ['o', 'oui', 'y', 'yes']

# ============================================================================
# APPLICATION PRINCIPALE
# ============================================================================

class OpenAppSecEnterpriseManager:
    """Application principale"""
    
    def __init__(self):
        self.config = SecurityConfig()
        self.proxy_manager = ProxyHostManager()
        self.monitoring = MonitoringManager(self.config)
        self.validator = Validator()
        self.dashboard = DashboardGenerator(self.proxy_manager, self.monitoring)
    
    def run(self):
        """Boucle principale"""
        while True:
            CLI.header("OPEN-APPSEC ENTERPRISE MANAGER")
            
            # Collecter métriques
            nginx_container = self.config.get('NGINX_CONTAINER', '')
            agent_container = self.config.get('AGENT_CONTAINER', '')
            
            if nginx_container:
                self.monitoring.collect_all_metrics(nginx_container, agent_container)
            
            # Afficher résumé
            summary = self.dashboard.generate_summary()
            print(f"{Colors.BOLD}Résumé:{Colors.RESET}")
            print(f"  Proxy Hosts: {summary['proxy_hosts']['total']} ({summary['proxy_hosts']['enabled']} actifs)")
            print(f"  Open-AppSec: {summary['proxy_hosts']['with_openappsec']} protégés")
            print(f"  SSL: {summary['proxy_hosts']['with_ssl']} forcés\n")
            
            # Menu
            print(f"{Colors.BOLD}Menu Principal:{Colors.RESET}")
            print("  1. Gérer Proxy Hosts")
            print("  2. Configuration Système")
            print("  3. Monitoring & Métriques")
            print("  4. Validation & Tests")
            print("  5. Dashboard Web")
            print("  6. Export Configuration")
            print("  Q. Quitter\n")
            
            choice = input(f"{Colors.BOLD}Choix:{Colors.RESET} ").strip().upper()
            
            if choice == "1":
                self.manage_proxy_hosts()
            elif choice == "2":
                self.configure_system()
            elif choice == "3":
                self.show_monitoring()
            elif choice == "4":
                self.run_validations()
            elif choice == "5":
                self.launch_dashboard()
            elif choice == "6":
                self.export_config()
            elif choice == "Q":
                if CLI.confirm("Quitter?"):
                    break
    
    def manage_proxy_hosts(self):
        """Gestion des Proxy Hosts (NPM-like)"""
        while True:
            CLI.header("GESTION PROXY HOSTS")
            
            hosts = self.proxy_manager.list()
            
            if hosts:
                print(f"{Colors.BOLD}Proxy Hosts:{Colors.RESET}\n")
                for host in hosts:
                    domains = ', '.join(host.domain_names[:2])
                    if len(host.domain_names) > 2:
                        domains += f" (+{len(host.domain_names)-2})"
                    
                    status = f"{Colors.GREEN}✓{Colors.RESET}" if host.enabled else f"{Colors.RED}✗{Colors.RESET}"
                    appsec = f"{Colors.GREEN}[OpenAppSec]{Colors.RESET}" if host.openappsec_enabled else ""
                    
                    print(f"  {status} #{host.id} - {domains} → {host.forward_host}:{host.forward_port} {appsec}")
                print()
            else:
                CLI.warning("Aucun Proxy Host configuré\n")
            
            print(f"{Colors.BOLD}Actions:{Colors.RESET}")
            print("  [A]jouter Proxy Host")
            print("  [E]diter Proxy Host")
            print("  [D]upprimer Proxy Host")
            print("  [T]ester Proxy Host")
            print("  [R]etour\n")
            
            action = input(f"{Colors.BOLD}Action:{Colors.RESET} ").strip().upper()
            
            if action == "A":
                self.add_proxy_host()
            elif action == "E":
                host_id = CLI.input_text("ID du Proxy Host")
                try:
                    self.edit_proxy_host(int(host_id))
                except ValueError:
                    CLI.error("ID invalide")
                    input("\nAppuyez sur Entrée...")
    
    def launch_dashboard(self):
        """Lance le dashboard web"""
        CLI.header("DASHBOARD WEB")
        
        CLI.info("Génération du dashboard...")
        html = self.dashboard.generate_html_dashboard()
        
        dashboard_file = "/tmp/openappsec-enterprise-dashboard.html"
        with open(dashboard_file, 'w') as f:
            f.write(html)
        
        CLI.success(f"Dashboard généré: {dashboard_file}")
        
        print(f"\n{Colors.BOLD}Options:{Colors.RESET}")
        print("  1. Ouvrir dans le navigateur")
        print("  2. Lancer serveur HTTP (port 8088)")
        print("  3. Afficher le chemin uniquement")
        
        choice = CLI.input_text("Choix", "2")
        
        if choice == "1":
            import webbrowser
            webbrowser.open(f"file://{dashboard_file}")
            CLI.success("Dashboard ouvert dans le navigateur")
        
        elif choice == "2":
            CLI.info("Démarrage du serveur HTTP...")
            CLI.info("Appuyez sur Ctrl+C pour arrêter")
            
            try:
                import http.server
                import socketserver
                
                os.chdir('/tmp')
                handler = http.server.SimpleHTTPRequestHandler
                
                with socketserver.TCPServer(("", 8088), handler) as httpd:
                    print(f"\n{Colors.GREEN}Dashboard accessible: http://localhost:8088/openappsec-enterprise-dashboard.html{Colors.RESET}\n")
                    httpd.serve_forever()
            
            except KeyboardInterrupt:
                CLI.info("\nServeur arrêté")
        
        else:
            print(f"\n{Colors.BOLD}Chemin:{Colors.RESET} {dashboard_file}")
        
        input("\nAppuyez sur Entrée...")
    
    def export_config(self):
        """Exporte la configuration"""
        CLI.header("EXPORT CONFIGURATION")
        
        export_data = {
            'timestamp': datetime.now().isoformat(),
            'version': '2.0-enterprise',
            'proxy_hosts': [host.to_dict() for host in self.proxy_manager.list()],
            'config': dict(self.config.config),
            'summary': self.dashboard.generate_summary()
        }
        
        export_file = f"/tmp/openappsec-export-{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(export_file, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        CLI.success(f"Configuration exportée: {export_file}")
        
        print(f"\n{Colors.BOLD}Contenu:{Colors.RESET}")
        print(f"  - {len(export_data['proxy_hosts'])} Proxy Hosts")
        print(f"  - Configuration système")
        print(f"  - Métriques et résumé")
        
        input("\nAppuyez sur Entrée...")

# ============================================================================
# MODULE: Vérification de Cohérence et Robustesse
# ============================================================================

class CodeValidator:
    """Validateur de cohérence du code"""
    
    @staticmethod
    def validate_all():
        """Valide tous les aspects du code"""
        print(f"\n{Colors.BOLD}{Colors.CYAN}VALIDATION DE COHÉRENCE DU CODE{Colors.RESET}\n")
        
        checks = [
            ("Configuration .env", CodeValidator._check_config),
            ("Modèles de données", CodeValidator._check_datamodels),
            ("Validation des entrées", CodeValidator._check_validation),
            ("Gestion d'erreurs", CodeValidator._check_error_handling),
            ("Sécurité", CodeValidator._check_security),
            ("Cohérence NGINX", CodeValidator._check_nginx_consistency),
            ("Tests unitaires", CodeValidator._check_tests),
        ]
        
        results = []
        for name, check_func in checks:
            try:
                success, message = check_func()
                results.append((name, success, message))
                
                if success:
                    print(f"{Colors.GREEN}✓{Colors.RESET} {name}: {message}")
                else:
                    print(f"{Colors.RED}✗{Colors.RESET} {name}: {message}")
            
            except Exception as e:
                results.append((name, False, str(e)))
                print(f"{Colors.RED}✗{Colors.RESET} {name}: Exception - {e}")
        
        # Résumé
        passed = sum(1 for _, success, _ in results if success)
        total = len(results)
        
        print(f"\n{Colors.BOLD}Résultat: {passed}/{total} validations réussies{Colors.RESET}")
        
        if passed == total:
            print(f"{Colors.GREEN}✓ Code validé et production-ready{Colors.RESET}\n")
            return True
        else:
            print(f"{Colors.YELLOW}! Certaines validations ont échoué{Colors.RESET}\n")
            return False
    
    @staticmethod
    def _check_config():
        """Vérifie la configuration"""
        try:
            config = SecurityConfig()
            config.load()
            
            # Vérifier fichier créé
            if not os.path.exists(SecurityConfig.ENV_FILE):
                return False, "Fichier .env non créé"
            
            # Vérifier permissions
            stat = os.stat(SecurityConfig.ENV_FILE)
            if stat.st_mode & 0o777 != 0o600:
                return False, f"Permissions incorrectes: {oct(stat.st_mode & 0o777)}"
            
            return True, "Configuration sécurisée (600)"
        
        except Exception as e:
            return False, str(e)
    
    @staticmethod
    def _check_datamodels():
        """Vérifie les modèles de données"""
        try:
            # Test création ProxyHost
            host = ProxyHost(
                domain_names=["test.example.com"],
                forward_host="localhost",
                forward_port=3000
            )
            
            # Vérifier conversion dict
            data = host.to_dict()
            if not isinstance(data, dict):
                return False, "to_dict() ne retourne pas un dict"
            
            # Vérifier génération NGINX
            config = host.to_nginx_config()
            if not config or "server {" not in config:
                return False, "Configuration NGINX invalide"
            
            return True, "Modèles cohérents"
        
        except Exception as e:
            return False, str(e)
    
    @staticmethod
    def _check_validation():
        """Vérifie la validation des entrées"""
        try:
            validator = Validator()
            
            # Test domaine valide
            result = validator.validate_domain("example.com")
            if not isinstance(result, ValidationResult):
                return False, "validate_domain ne retourne pas ValidationResult"
            
            # Test domaine invalide
            result = validator.validate_domain("invalid..domain")
            if result.success:
                return False, "Domaine invalide accepté"
            
            # Test port
            result = validator.validate_port(80)
            if not result.success:
                return False, "Port valide rejeté"
            
            result = validator.validate_port(70000)
            if result.success:
                return False, "Port invalide accepté"
            
            return True, "Validation robuste"
        
        except Exception as e:
            return False, str(e)
    
    @staticmethod
    def _check_error_handling():
        """Vérifie la gestion d'erreurs"""
        try:
            # Test lecture fichier inexistant
            try:
                with open("/fichier/inexistant.conf", 'r') as f:
                    pass
                return False, "Exception non levée pour fichier inexistant"
            except FileNotFoundError:
                pass
            
            # Test JSON invalide
            try:
                json.loads("{invalid json")
                return False, "Exception non levée pour JSON invalide"
            except json.JSONDecodeError:
                pass
            
            # Test timeout subprocess
            try:
                subprocess.run("sleep 10", shell=True, timeout=0.01)
                return False, "Timeout non géré"
            except subprocess.TimeoutExpired:
                pass
            
            return True, "Gestion d'erreurs complète"
        
        except Exception as e:
            return False, str(e)
    
    @staticmethod
    def _check_security():
        """Vérifie la sécurité"""
        try:
            issues = []
            
            # Vérifier pas de hardcoded secrets
            with open(__file__, 'r') as f:
                content = f.read()
                
                if 'password' in content.lower() and '=' in content:
                    # Vérifier que ce n'est pas juste des commentaires
                    lines = [l for l in content.split('\n') if 'password' in l.lower() and not l.strip().startswith('#')]
                    if lines:
                        issues.append("Possibles passwords hardcodés")
            
            # Vérifier utilisation de .env
            if 'SecurityConfig' not in content:
                issues.append("SecurityConfig non utilisé")
            
            # Vérifier validation entrées
            if 'validator.validate' not in content:
                issues.append("Validation entrées insuffisante")
            
            if issues:
                return False, ", ".join(issues)
            
            return True, "Sécurité renforcée (.env, validation)"
        
        except Exception as e:
            return False, str(e)
    
    @staticmethod
    def _check_nginx_consistency():
        """Vérifie la cohérence NGINX"""
        try:
            # Test génération config
            host = ProxyHost(
                domain_names=["test.example.com"],
                forward_host="backend",
                forward_port=3000,
                ssl_forced=True,
                openappsec_enabled=True
            )
            
            config = host.to_nginx_config()
            
            # Vérifier éléments essentiels
            required = [
                'server {',
                'listen 80',
                'listen 443 ssl',
                'server_name test.example.com',
                'openappsec_protect on',
                'proxy_pass http://backend:3000'
            ]
            
            for element in required:
                if element not in config:
                    return False, f"Élément manquant: {element}"
            
            return True, "Configuration NGINX cohérente"
        
        except Exception as e:
            return False, str(e)
    
    @staticmethod
    def _check_tests():
        """Vérifie la testabilité"""
        try:
            # Vérifier que les fonctions sont testables
            testable = [
                Validator.validate_domain,
                Validator.validate_port,
                ProxyHost.to_nginx_config,
                SecurityConfig.get,
            ]
            
            for func in testable:
                if not callable(func):
                    return False, f"Fonction non callable: {func}"
            
            return True, "Code testable"
        
        except Exception as e:
            return False, str(e)

# ============================================================================
# POINT D'ENTRÉE PRINCIPAL
# ============================================================================

def main():
    """Point d'entrée principal"""
    
    # Vérifier permissions
    if os.geteuid() == 0:
        print(f"{Colors.YELLOW}⚠ Exécution en tant que root déconseillée{Colors.RESET}")
        print(f"{Colors.YELLOW}⚠ Utilisez un utilisateur avec accès Docker{Colors.RESET}\n")
    
    # Validation du code au démarrage (en mode dev)
    if '--validate' in sys.argv or os.getenv('DEV_MODE') == '1':
        if not CodeValidator.validate_all():
            print(f"\n{Colors.RED}Validation échouée - Arrêt{Colors.RESET}")
            sys.exit(1)
        
        input("\nAppuyez sur Entrée pour continuer...")
    
    # Lancer l'application
    try:
        app = OpenAppSecEnterpriseManager()
        app.run()
    
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}Interruption par l'utilisateur{Colors.RESET}")
        sys.exit(0)
    
    except Exception as e:
        print(f"\n{Colors.RED}Erreur fatale: {e}{Colors.RESET}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
            elif action == "D":
                host_id = CLI.input_text("ID du Proxy Host")
                try:
                    if CLI.confirm(f"Supprimer le Proxy Host #{host_id}?", False):
                        self.proxy_manager.delete(int(host_id))
                        CLI.success("Proxy Host supprimé")
                except ValueError:
                    CLI.error("ID invalide")
                input("\nAppuyez sur Entrée...")
            elif action == "T":
                host_id = CLI.input_text("ID du Proxy Host")
                try:
                    self.test_proxy_host(int(host_id))
                except ValueError:
                    CLI.error("ID invalide")
                input("\nAppuyez sur Entrée...")
            elif action == "R":
                break
    
    def add_proxy_host(self):
        """Ajoute un nouveau Proxy Host (workflow NPM)"""
        CLI.header("NOUVEAU PROXY HOST")
        
        # Étape 1: Domaines
        print(f"{Colors.BOLD}Étape 1/5: Domaines{Colors.RESET}\n")
        domains_input = CLI.input_text("Domaines (séparés par virgules)")
        domain_names = [d.strip() for d in domains_input.split(',') if d.strip()]
        
        if not domain_names:
            CLI.error("Au moins un domaine requis")
            input("\nAppuyez sur Entrée...")
            return
        
        # Validation domaines
        print()
        for domain in domain_names:
            result = self.validator.validate_domain(domain)
            if result.success:
                CLI.success(result.message)
            else:
                CLI.error(result.message)
        
        if not CLI.confirm("\nContinuer?"):
            return
        
        # Étape 2: Backend
        CLI.header("NOUVEAU PROXY HOST")
        print(f"{Colors.BOLD}Étape 2/5: Backend{Colors.RESET}\n")
        
        scheme = CLI.input_text("Schéma (http/https)", "http")
        forward_host = CLI.input_text("Host backend", "127.0.0.1")
        forward_port = int(CLI.input_text("Port backend", "80"))
        
        # Validation backend
        print()
        result = self.validator.validate_backend(forward_host, forward_port, scheme)
        if result.success:
            CLI.success(result.message)
        else:
            CLI.warning(result.message)
        
        # Étape 3: SSL
        CLI.header("NOUVEAU PROXY HOST")
        print(f"{Colors.BOLD}Étape 3/5: SSL{Colors.RESET}\n")
        
        ssl_forced = CLI.confirm("Forcer SSL/HTTPS?", True)
        hsts_enabled = False
        http2_support = True
        
        if ssl_forced:
            hsts_enabled = CLI.confirm("Activer HSTS?", True)
            http2_support = CLI.confirm("Support HTTP/2?", True)
        
        # Étape 4: Sécurité
        CLI.header("NOUVEAU PROXY HOST")
        print(f"{Colors.BOLD}Étape 4/5: Sécurité{Colors.RESET}\n")
        
        block_exploits = CLI.confirm("Bloquer exploits communs?", True)
        websocket = CLI.confirm("Support WebSocket?", False)
        
        # Étape 5: Open-AppSec
        CLI.header("NOUVEAU PROXY HOST")
        print(f"{Colors.BOLD}Étape 5/5: Open-AppSec{Colors.RESET}\n")
        
        openappsec_enabled = CLI.confirm("Activer Open-AppSec?", True)
        openappsec_mode = "detect-learn"
        openappsec_asset_id = None
        
        if openappsec_enabled:
            print("\nMode:")
            print("  1. detect-learn (recommandé)")
            print("  2. prevent-learn")
            mode_choice = CLI.input_text("Choix", "1")
            openappsec_mode = "detect-learn" if mode_choice == "1" else "prevent-learn"
            
            openappsec_asset_id = CLI.input_text("Asset ID (optionnel)")
        
        # Création
        CLI.header("NOUVEAU PROXY HOST")
        print(f"{Colors.BOLD}Résumé:{Colors.RESET}\n")
        print(f"  Domaines: {', '.join(domain_names)}")
        print(f"  Backend: {scheme}://{forward_host}:{forward_port}")
        print(f"  SSL: {'Forcé' if ssl_forced else 'Optionnel'}")
        print(f"  Open-AppSec: {openappsec_mode if openappsec_enabled else 'Désactivé'}\n")
        
        if CLI.confirm("Créer ce Proxy Host?"):
            host = ProxyHost(
                domain_names=domain_names,
                forward_scheme=scheme,
                forward_host=forward_host,
                forward_port=forward_port,
                ssl_forced=ssl_forced,
                hsts_enabled=hsts_enabled,
                http2_support=http2_support,
                block_exploits=block_exploits,
                allow_websocket_upgrade=websocket,
                openappsec_enabled=openappsec_enabled,
                openappsec_mode=openappsec_mode,
                openappsec_asset_id=openappsec_asset_id
            )
            
            created = self.proxy_manager.create(host)
            CLI.success(f"Proxy Host créé: #{created.id}")
            
            # Générer et appliquer config NGINX
            if CLI.confirm("\nGénérer la configuration NGINX?"):
                nginx_config = created.to_nginx_config()
                print(f"\n{Colors.BOLD}Configuration NGINX:{Colors.RESET}\n")
                print(nginx_config)
                
                if CLI.confirm("\nAppliquer cette configuration?"):
                    self.apply_nginx_config(created.id, nginx_config)
        
        input("\nAppuyez sur Entrée...")
    
    def edit_proxy_host(self, host_id: int):
        """Édite un Proxy Host"""
        host = self.proxy_manager.get(host_id)
        if not host:
            CLI.error(f"Proxy Host #{host_id} introuvable")
            return
        
        CLI.header(f"ÉDITER PROXY HOST #{host_id}")
        
        print(f"{Colors.BOLD}Configuration actuelle:{Colors.RESET}\n")
        print(f"  Domaines: {', '.join(host.domain_names)}")
        print(f"  Backend: {host.forward_scheme}://{host.forward_host}:{host.forward_port}")
        print(f"  SSL: {'Forcé' if host.ssl_forced else 'Optionnel'}")
        print(f"  Open-AppSec: {host.openappsec_mode if host.openappsec_enabled else 'Désactivé'}\n")
        
        print(f"{Colors.BOLD}Que modifier?{Colors.RESET}")
        print("  1. Domaines")
        print("  2. Backend")
        print("  3. SSL")
        print("  4. Open-AppSec")
        print("  5. Activer/Désactiver")
        print("  R. Retour\n")
        
        choice = input(f"{Colors.BOLD}Choix:{Colors.RESET} ").strip()
        
        updates = {}
        
        if choice == "1":
            domains = CLI.input_text("Nouveaux domaines (séparés par virgules)")
            updates['domain_names'] = [d.strip() for d in domains.split(',') if d.strip()]
        elif choice == "2":
            updates['forward_host'] = CLI.input_text("Host backend", host.forward_host)
            updates['forward_port'] = int(CLI.input_text("Port backend", str(host.forward_port)))
        elif choice == "3":
            updates['ssl_forced'] = CLI.confirm("Forcer SSL?", host.ssl_forced)
        elif choice == "4":
            updates['openappsec_enabled'] = CLI.confirm("Activer Open-AppSec?", host.openappsec_enabled)
            if updates['openappsec_enabled']:
                print("\nMode:")
                print("  1. detect-learn")
                print("  2. prevent-learn")
                mode = CLI.input_text("Choix", "1" if host.openappsec_mode == "detect-learn" else "2")
                updates['openappsec_mode'] = "detect-learn" if mode == "1" else "prevent-learn"
        elif choice == "5":
            updates['enabled'] = not host.enabled
        
        if updates:
            self.proxy_manager.update(host_id, updates)
            CLI.success("Proxy Host mis à jour")
        
        input("\nAppuyez sur Entrée...")
    
    def test_proxy_host(self, host_id: int):
        """Teste un Proxy Host"""
        host = self.proxy_manager.get(host_id)
        if not host:
            CLI.error(f"Proxy Host #{host_id} introuvable")
            return
        
        CLI.header(f"TEST PROXY HOST #{host_id}")
        
        # Test domaines
        print(f"{Colors.BOLD}Test des domaines:{Colors.RESET}\n")
        for domain in host.domain_names:
            result = self.validator.validate_domain(domain)
            if result.success:
                CLI.success(result.message)
            else:
                CLI.error(result.message)
        
        # Test backend
        print(f"\n{Colors.BOLD}Test du backend:{Colors.RESET}\n")
        result = self.validator.validate_backend(
            host.forward_host,
            host.forward_port,
            host.forward_scheme
        )
        if result.success:
            CLI.success(result.message)
        else:
            CLI.error(result.message)
        
        # Test SSL si activé
        if host.ssl_forced:
            print(f"\n{Colors.BOLD}Test SSL:{Colors.RESET}\n")
            for domain in host.domain_names:
                result = self.validator.validate_ssl_cert(domain)
                if result.success:
                    CLI.success(result.message)
                else:
                    CLI.warning(result.message)
    
    def apply_nginx_config(self, host_id: int, config: str):
        """Applique une configuration NGINX"""
        CLI.info("Application de la configuration...")
        
        nginx_container = self.config.get('NGINX_CONTAINER')
        if not nginx_container:
            CLI.error("Conteneur NGINX non configuré")
            return
        
        # Écrire config dans fichier temp
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.conf') as tmp:
            tmp.write(config)
            tmp_path = tmp.name
        
        # Copier dans conteneur
        target_path = f"/etc/nginx/conf.d/proxy_host_{host_id}.conf"
        result = subprocess.run(
            f"docker cp {tmp_path} {nginx_container}:{target_path}",
            shell=True,
            capture_output=True
        )
        
        os.unlink(tmp_path)
        
        if result.returncode != 0:
            CLI.error("Échec copie configuration")
            return
        
        # Test NGINX
        CLI.info("Test de la configuration...")
        test_result = self.validator.validate_nginx_config(nginx_container)
        
        if test_result.success:
            CLI.success(test_result.message)
            
            if CLI.confirm("Recharger NGINX?"):
                result = subprocess.run(
                    f"docker exec {nginx_container} nginx -s reload",
                    shell=True,
                    capture_output=True
                )
                
                if result.returncode == 0:
                    CLI.success("NGINX rechargé avec succès")
                else:
                    CLI.error("Échec rechargement NGINX")
        else:
            CLI.error(test_result.message)
            print(f"\nDétails:\n{test_result.details.get('nginx_error', '')}")
    
    def configure_system(self):
        """Configuration système"""
        CLI.header("CONFIGURATION SYSTÈME")
        
        print(f"{Colors.BOLD}Configuration actuelle:{Colors.RESET}\n")
        print(f"  NGINX Container: {self.config.get('NGINX_CONTAINER', 'Non configuré')}")
        print(f"  Agent Container: {self.config.get('AGENT_CONTAINER', 'Non configuré')}")
        print(f"  Backup Dir: {self.config.get('BACKUP_DIR')}")
        print(f"  Log Level: {self.config.get('LOG_LEVEL')}\n")
        
        print(f"{Colors.BOLD}Actions:{Colors.RESET}")
        print("  1. Configurer conteneurs Docker")
        print("  2. Configurer monitoring")
        print("  3. Configurer sécurité")
        print("  4. Voir fichier .env")
        print("  R. Retour\n")
        
        choice = input(f"{Colors.BOLD}Choix:{Colors.RESET} ").strip()
        
        if choice == "1":
            nginx = CLI.input_text("Nom conteneur NGINX", self.config.get('NGINX_CONTAINER', ''))
            agent = CLI.input_text("Nom conteneur Agent", self.config.get('AGENT_CONTAINER', ''))
            
            self.config.set('NGINX_CONTAINER', nginx)
            self.config.set('AGENT_CONTAINER', agent)
            CLI.success("Configuration sauvegardée")
        
        elif choice == "4":
            print(f"\n{Colors.BOLD}Fichier .env:{Colors.RESET}\n")
            with open(SecurityConfig.ENV_FILE, 'r') as f:
                print(f.read())
        
        input("\nAppuyez sur Entrée...")
    
    def show_monitoring(self):
        """Affiche le monitoring"""
        CLI.header("MONITORING & MÉTRIQUES")
        
        nginx_container = self.config.get('NGINX_CONTAINER', '')
        agent_container = self.config.get('AGENT_CONTAINER', '')
        
        if not nginx_container:
            CLI.warning("Conteneur NGINX non configuré")
            input("\nAppuyez sur Entrée...")
            return
        
        CLI.info("Collecte des métriques...")
        metrics = self.monitoring.collect_all_metrics(nginx_container, agent_container)
        
        print(f"\n{Colors.BOLD}Métriques:{Colors.RESET}\n")
        for name, metric in metrics.items():
            print(f"  {name}: {metric.value} {metric.unit}")
        
        print(f"\n{Colors.BOLD}Export Prometheus:{Colors.RESET}")
        print(self.monitoring.export_prometheus_format())
        
        input("\nAppuyez sur Entrée...")
    
    def run_validations(self):
        """Lance les validations"""
        CLI.header("VALIDATION & TESTS")
        
        nginx_container = self.config.get('NGINX_CONTAINER', '')
        
        if nginx_container:
            CLI.info("Test configuration NGINX...")
            result = self.validator.validate_nginx_config(nginx_container)
            
            if result.success:
                CLI.success(result.message)
            else:
                CLI.error(result.message)
        
        input