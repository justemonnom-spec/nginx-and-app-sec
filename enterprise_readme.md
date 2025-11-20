# Open-AppSec Enterprise Manager

**Version Enterprise** avec UX inspirée de Nginx Proxy Manager, monitoring intégré, et validation complète.

## 🎯 Vue d'Ensemble

### Fonctionnalités Principales

#### 🔐 Sécurité Renforcée
- **Fichier .env** : Toutes les variables sensibles stockées de manière sécurisée (permissions 600)
- **Validation complète** : Domaines (nslookup), backends (curl), ports, SSL
- **Aucun secret hardcodé** : Configuration externalisée
- **Gestion d'erreurs robuste** : Try-catch exhaustif avec rollback

#### 🚀 Proxy Hosts (NPM-like)
- **Workflow conversationnel** : 5 étapes guidées
- **Gestion CRUD complète** : Create, Read, Update, Delete
- **Configuration avancée** : SSL, HSTS, HTTP/2, WebSocket, exploits
- **Open-AppSec intégré** : Mode detect/prevent, asset ID
- **Génération NGINX** : Configuration automatique et validée

#### 📊 Monitoring & Métriques
- **Collecte automatique** : NGINX et Open-AppSec
- **Format Prometheus** : Export compatible
- **Métriques en temps réel** :
  - nginx_up
  - nginx_requests_total
  - openappsec_agent_up
  - openappsec_attacks_detected_1h

#### 🎨 Dashboard Web Moderne
- **Design élégant** : Sans emojis, composants SVG
- **Résumé complet** : Stats, sécurité, proxy hosts, métriques
- **Visualisation config** : JSON formaté
- **Responsive** : Adapté mobile/desktop

#### ✅ Validation Multi-Niveaux
- **nslookup** : Résolution DNS des domaines
- **curl** : Accessibilité des backends
- **nginx -t** : Syntaxe configuration
- **openssl** : Validité certificats SSL
- **Cohérence code** : 7 validations internes

---

## 📋 Installation

### Prérequis

```bash
# Système
- Python 3.7+
- Docker avec accès utilisateur
- curl, nslookup, openssl (outils système)

# Vérification
python3 --version
docker ps
curl --version
nslookup localhost
```

### Installation Rapide

```bash
# 1. Télécharger
wget https://votre-url/openappsec_enterprise.py
chmod +x openappsec_enterprise.py

# 2. Premier lancement (crée .env)
python3 openappsec_enterprise.py

# 3. Configurer les conteneurs
Menu > 2 (Configuration) > 1 (Conteneurs Docker)
NGINX Container: nginx-container
Agent Container: appsec-agent

# 4. Mode développement (validation)
DEV_MODE=1 python3 openappsec_enterprise.py
# ou
python3 openappsec_enterprise.py --validate
```

---

## 🔧 Architecture

### Structure Modulaire

```
openappsec_enterprise.py
├── SecurityConfig           # Configuration .env sécurisée
├── Validator                # Validation (nslookup, curl, nginx -t)
├── ProxyHost (dataclass)    # Modèle Proxy Host NPM-like
├── ProxyHostManager         # CRUD + persistance JSON
├── MonitoringManager        # Collecte métriques Prometheus
├── DashboardGenerator       # HTML dashboard
├── CLI                      # Interface conversationnelle
├── OpenAppSecEnterpriseManager  # Application principale
└── CodeValidator            # Auto-validation du code
```

### Fichiers Générés

```
.openappsec.env                    # Configuration (600)
/var/lib/openappsec/
├── proxy_hosts.json               # Proxy Hosts (600)
└── metrics.json                   # Métriques

/tmp/
├── openappsec-enterprise-dashboard.html
└── openappsec-export-YYYYMMDD_HHMMSS.json
```

---

## 🚀 Guide d'Utilisation

### Menu Principal

```
═══════════════════════════════════════════════════════════════════
             OPEN-APPSEC ENTERPRISE MANAGER              
═══════════════════════════════════════════════════════════════════

Résumé:
  Proxy Hosts: 5 (4 actifs)
  Open-AppSec: 3 protégés
  SSL: 4 forcés

Menu Principal:
  1. Gérer Proxy Hosts
  2. Configuration Système
  3. Monitoring & Métriques
  4. Validation & Tests
  5. Dashboard Web
  6. Export Configuration
  Q. Quitter

Choix:
```

### 1. Gérer Proxy Hosts (NPM-like)

#### Ajouter un Proxy Host

**Étape 1/5 : Domaines**
```
> Domaines (séparés par virgules): app.example.com, www.app.example.com

✓ Domaine résolu: app.example.com
✓ Domaine résolu: www.app.example.com

? Continuer? [O/n]:
```

**Étape 2/5 : Backend**
```
> Schéma (http/https) [http]: http
> Host backend [127.0.0.1]: backend-service
> Port backend [80]: 3000

✓ Backend accessible: http://backend-service:3000
```

**Étape 3/5 : SSL**
```
? Forcer SSL/HTTPS? [O/n]: O
? Activer HSTS? [O/n]: O
? Support HTTP/2? [O/n]: O
```

**Étape 4/5 : Sécurité**
```
? Bloquer exploits communs? [O/n]: O
? Support WebSocket? [o/N]: N
```

**Étape 5/5 : Open-AppSec**
```
? Activer Open-AppSec? [O/n]: O

Mode:
  1. detect-learn (recommandé)
  2. prevent-learn
> Choix [1]: 1

> Asset ID (optionnel): app-frontend
```

**Résumé**
```
Résumé:
  Domaines: app.example.com, www.app.example.com
  Backend: http://backend-service:3000
  SSL: Forcé
  Open-AppSec: detect-learn

? Créer ce Proxy Host? [O/n]: O

✓ Proxy Host créé: #5

Configuration NGINX:

server {
    listen 80;
    listen 443 ssl http2;
    server_name app.example.com www.app.example.com;
    
    # Open-AppSec Protection
    openappsec_protect on;
    openappsec_mode detect-learn;
    openappsec_asset_id "app-frontend";
    
    # Block Common Exploits
    include /etc/nginx/block-exploits.conf;
    
    add_header Strict-Transport-Security "max-age=31536000" always;
    
    if ($scheme != "https") {
        return 301 https://$host$request_uri;
    }
    
    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://backend-service:3000;
    }
}

? Appliquer cette configuration? [O/n]: O

i Application de la configuration...
i Test de la configuration...
✓ Configuration NGINX valide

? Recharger NGINX? [O/n]: O
✓ NGINX rechargé avec succès
```

#### Éditer un Proxy Host

```
═══════════════════════════════════════════════════════════════════
                  ÉDITER PROXY HOST #5                              
═══════════════════════════════════════════════════════════════════

Configuration actuelle:
  Domaines: app.example.com, www.app.example.com
  Backend: http://backend-service:3000
  SSL: Forcé
  Open-AppSec: detect-learn

Que modifier?
  1. Domaines
  2. Backend
  3. SSL
  4. Open-AppSec
  5. Activer/Désactiver
  R. Retour

Choix: 4

? Activer Open-AppSec? [O/n]: O

Mode:
  1. detect-learn
  2. prevent-learn
> Choix [1]: 2

✓ Proxy Host mis à jour
```

#### Tester un Proxy Host

```
═══════════════════════════════════════════════════════════════════
                    TEST PROXY HOST #5                              
═══════════════════════════════════════════════════════════════════

Test des domaines:

✓ Domaine résolu: app.example.com
✓ Domaine résolu: www.app.example.com

Test du backend:

✓ Backend accessible: http://backend-service:3000

Test SSL:

✓ Certificat SSL valide pour app.example.com
  notBefore: Jan 1 00:00:00 2025 GMT
  notAfter:  Jan 1 00:00:00 2026 GMT
```

### 2. Configuration Système

```
═══════════════════════════════════════════════════════════════════
                    CONFIGURATION SYSTÈME                           
═══════════════════════════════════════════════════════════════════

Configuration actuelle:
  NGINX Container: nginx-container
  Agent Container: appsec-agent
  Backup Dir: /var/backups/nginx-openappsec
  Log Level: info

Actions:
  1. Configurer conteneurs Docker
  2. Configurer monitoring
  3. Configurer sécurité
  4. Voir fichier .env
  R. Retour

Choix: 4

Fichier .env:

# Open-AppSec Enterprise Configuration
# Updated: 2025-01-19T14:30:22

AGENT_CONTAINER=appsec-agent
BACKUP_DIR=/var/backups/nginx-openappsec
BACKUP_RETENTION_DAYS=30
BLOCK_EXPLOITS=true
ENFORCE_SSL=true
GRAFANA_ENABLED=false
GRAFANA_PORT=3000
LOG_FILE=/var/log/openappsec-manager.log
LOG_LEVEL=info
NGINX_CONTAINER=nginx-container
PROMETHEUS_ENABLED=false
PROMETHEUS_PORT=9090
RATE_LIMIT_ENABLED=true
```

### 3. Monitoring & Métriques

```
═══════════════════════════════════════════════════════════════════
                   MONITORING & MÉTRIQUES                           
═══════════════════════════════════════════════════════════════════

i Collecte des métriques...

Métriques:

  nginx_up: 1.0 boolean
  nginx_requests_total: 15420.0 requests
  openappsec_agent_up: 1.0 boolean
  openappsec_attacks_detected_1h: 3.0 attacks

Export Prometheus:

# HELP nginx_up boolean
# TYPE nginx_up gauge
nginx_up{container="nginx-container"} 1.0

# HELP nginx_requests_total requests
# TYPE nginx_requests_total gauge
nginx_requests_total{container="nginx-container"} 15420.0

# HELP openappsec_agent_up boolean
# TYPE openappsec_agent_up gauge
openappsec_agent_up{container="appsec-agent"} 1.0

# HELP openappsec_attacks_detected_1h attacks
# TYPE openappsec_attacks_detected_1h gauge
openappsec_attacks_detected_1h{container="appsec-agent",period="1h"} 3.0
```

### 4. Validation & Tests

```
═══════════════════════════════════════════════════════════════════
                     VALIDATION & TESTS                             
═══════════════════════════════════════════════════════════════════

i Test configuration NGINX...
✓ Configuration NGINX valide
  nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
  nginx: configuration file /etc/nginx/nginx.conf test is successful
```

### 5. Dashboard Web

```
═══════════════════════════════════════════════════════════════════
                       DASHBOARD WEB                                
═══════════════════════════════════════════════════════════════════

i Génération du dashboard...
✓ Dashboard généré: /tmp/openappsec-enterprise-dashboard.html

Options:
  1. Ouvrir dans le navigateur
  2. Lancer serveur HTTP (port 8088)
  3. Afficher le chemin uniquement

> Choix [2]: 2

i Démarrage du serveur HTTP...
i Appuyez sur Ctrl+C pour arrêter

Dashboard accessible: http://localhost:8088/openappsec-enterprise-dashboard.html
```

### 6. Export Configuration

```
═══════════════════════════════════════════════════════════════════
                    EXPORT CONFIGURATION                            
═══════════════════════════════════════════════════════════════════

✓ Configuration exportée: /tmp/openappsec-export-20250119_143022.json

Contenu:
  - 5 Proxy Hosts
  - Configuration système
  - Métriques et résumé
```

---

## 📊 Dashboard Web

### Vue d'Ensemble

Le dashboard affiche en temps réel :

**Stats Overview** (4 cartes)
- Proxy Hosts Total
- Hosts Actifs
- SSL Forcé
- Protégés Open-AppSec

**Sécurité** (4 métriques)
- SSL Forcé
- Block Exploits
- Mode Detect
- Mode Prevent

**Tableau Proxy Hosts**
- ID, Domaines, Backend, SSL, Open-AppSec, Statut

**Métriques en Temps Réel**
- nginx_up, nginx_requests_total
- openappsec_agent_up, openappsec_attacks_detected_1h

**Résumé Configuration**
- JSON complet formaté

### Captures d'Écran

```
┌─────────────────────────────────────────────────────────────┐
│  🛡 Open-AppSec Enterprise                                  │
│  Dashboard de monitoring et configuration                   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────┐  ┌──────┐  ┌──────┐  ┌──────┐                  │
│  │  5   │  │  4   │  │  4   │  │  3   │                  │
│  │Total │  │Actifs│  │ SSL  │  │AppSec│                  │
│  └──────┘  └──────┘  └──────┘  └──────┘                  │
│                                                             │
│  🔒 Sécurité                                               │
│  ┌─────┐  ┌─────┐  ┌─────┐  ┌─────┐                      │
│  │  4  │  │  4  │  │  2  │  │  1  │                      │
│  │ SSL │  │Block│  │Detect│  │Prev.│                      │
│  └─────┘  └─────┘  └─────┘  └─────┘                      │
│                                                             │
│  📋 Proxy Hosts                                            │
│  ┌──┬─────────────┬──────────┬─────┬──────────┬────────┐ │
│  │ID│ Domaines    │ Backend  │ SSL │OpenAppSec│ Statut │ │
│  ├──┼─────────────┼──────────┼─────┼──────────┼────────┤ │
│  │#5│app.ex...    │backend:80│ ✓   │detect    │  ✓     │ │
│  └──┴─────────────┴──────────┴─────┴──────────┴────────┘ │
│                                                             │
│  📊 Métriques                                              │
│  nginx_up: 1.0  |  requests: 15420  |  attacks: 3        │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔍 Validation Complète

### Auto-Validation au Démarrage

```bash
# Mode développement
DEV_MODE=1 python3 openappsec_enterprise.py
```

**7 Validations Effectuées :**

1. **Configuration**
   - Fichier .env créé
   - Permissions 600 vérifiées
   - ✓ Configuration sécurisée

2. **Modèles de données**
   - ProxyHost.to_dict() fonctionnel
   - to_nginx_config() génère config valide
   - ✓ Modèles cohérents

3. **Validation des entrées**
   - Domaines valides/invalides testés
   - Ports en limites testés
   - ✓ Validation robuste

4. **Gestion d'erreurs**
   - FileNotFoundError levée
   - JSONDecodeError levée
   - TimeoutExpired levée
   - ✓ Gestion d'erreurs complète

5. **Sécurité**
   - Pas de passwords hardcodés
   - SecurityConfig utilisé
   - Validation entrées présente
   - ✓ Sécurité renforcée

6. **Cohérence NGINX**
   - Tous les éléments requis présents
   - listen 80, listen 443
   - server_name, openappsec_protect, proxy_pass
   - ✓ Configuration NGINX cohérente

7. **Tests**
   - Fonctions testables
   - Toutes callable
   - ✓ Code testable

### Validation Runtime

**nslookup (Domaines)**
```bash
$ nslookup app.example.com
✓ Domaine résolu: app.example.com
  Address: 93.184.216.34
```

**curl (Backends)**
```bash
$ curl -I http://backend:3000
✓ Backend accessible
  HTTP/1.1 200 OK
```

**nginx -t (Configuration)**
```bash
$ docker exec nginx nginx -t
✓ Configuration valide
  syntax is ok
  test is successful
```

**openssl (SSL)**
```bash
$ openssl s_client -connect app.example.com:443
✓ Certificat SSL valide
  notAfter=Jan 1 00:00:00 2026 GMT
```

---

## 🔐 Sécurité

### Fichier .env (600)

**Emplacement** : `.openappsec.env` (racine du projet)

**Permissions** : `600` (rw-------)

**Contenu sécurisé** :
- Pas de secrets en clair dans le code
- Variables d'environnement externalisées
- Tokens API isolés

### Validation Entrées

**Toutes les entrées utilisateur validées** :
- Domaines : Regex + nslookup
- Ports : Limites 1-65535
- Backends : curl -I
- Configuration NGINX : nginx -t

### Gestion d'Erreurs

**Try-catch exhaustif** :
- Toutes les I/O
- Tous les subprocess
- Tous les JSON.loads
- Timeouts configurés

### Permissions Fichiers

```bash
.openappsec.env                      600 (rw-------)
/var/lib/openappsec/proxy_hosts.json 600 (rw-------)
/var/lib/openappsec/metrics.json     644 (rw-r--r--)
```

---

## 📈 Monitoring Prometheus/Grafana

### Export Métriques

**Format Prometheus natif** :

```prometheus
# HELP nginx_up boolean
# TYPE nginx_up gauge
nginx_up{container="nginx-container"} 1.0

# HELP nginx_requests_total requests
# TYPE nginx_requests_total gauge
nginx_requests_total{container="nginx-container"} 15420.0

# HELP openappsec_agent_up boolean
# TYPE openappsec_agent_up gauge
openappsec_agent_up{container="appsec-agent"} 1.0

# HELP openappsec_attacks_detected_1h attacks
# TYPE openappsec_attacks_detected_1h gauge
openappsec_attacks_detected_1h{container="appsec-agent",period="1h"} 3.0
```

### Intégration Prometheus

```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'openappsec-enterprise'
    static_configs:
      - targets: ['localhost:9090']
    metrics_path: '/metrics'
```

### Dashboards Grafana

**Panels recommandés** :
- Uptime NGINX/Agent
- Total requests
- Attacks détectées (gauge + graph)
- Proxy Hosts actifs

---

## 🛠 Dépannage

### Problème : .env non créé

```bash
# Vérifier
ls -la .openappsec.env

# Si absent, lancer
python3 openappsec_enterprise.py
# Le fichier sera créé automatiquement
```

### Problème : Permissions .env incorrectes

```bash
# Symptôme
✗ Configuration: Permissions incorrectes: 0o644

# Solution
chmod 600 .openappsec.env
```

### Problème : Domaine non résolu

```bash
# Symptôme
✗ Domaine non résolvable: app.example.com

# Diagnostic
nslookup app.example.com

# Solutions
1. Vérifier DNS
2. Ajouter dans /etc/hosts
3. Utiliser localhost pour tests
```

### Problème : Backend inaccessible

```bash
# Symptôme
✗ Backend inaccessible: http://backend:3000

# Diagnostic
curl -I http://backend:3000

# Solutions
1. Vérifier conteneur actif: docker ps
2. Vérifier réseau Docker
3. Tester depuis l'hôte
```

### Problème : Test NGINX échoue

```bash
# Symptôme
✗ Configuration NGINX invalide
  nginx: [emerg] unknown directive "openappsec_protect"

# Solution
1. Vérifier image NGINX avec module open-appsec
2. docker pull ghcr.io/openappsec/nginx:latest
3. Recréer le conteneur
```

---

## 🎓 Bonnes Pratiques

### Workflow Recommandé

```
Phase 1: Test (detect-learn)
├─ Créer Proxy Host en mode detect
├─ Surveiller logs 7 jours
├─ Ajuster exclusions si nécessaire
└─ Valider faux positifs

Phase 2: Protection (prevent-learn)
├─ Passer en mode prevent-learn
├─ Monitoring intensif 3-7 jours
├─ Ajuster règles
└─ Documenter incidents

Phase 3: Production (prevent)
├─ Mode prevent final
├─ Monitoring continu
├─ Backups réguliers
└─ Mises à jour policy
```

### Monitoring Continu

```bash
# Collecter métriques toutes les 5min
*/5 * * * * python3 -c "from openappsec_enterprise import *; m=MonitoringManager(SecurityConfig()); m.collect_all_metrics('nginx','agent')"

# Dashboard auto-refresh
watch -n 60 "curl -s http://localhost:8088/openappsec-enterprise-dashboard.html"
```

### Backups

```bash
# Export quotidien
0 2 * * * python3 /path/to/openappsec_enterprise.py --export

# Rotation 30 jours
0 3 * * * find /tmp -name "openappsec-export-*.json" -mtime +30 -delete
```

---

## 📝 API Programmatique

### Utilisation Python

```python
from openappsec_enterprise import (
    ProxyHost,
    ProxyHostManager,
    Validator,
    MonitoringManager,
    SecurityConfig
)

# Configuration
config = SecurityConfig()
config.set('NGINX_CONTAINER', 'nginx')

# Créer Proxy Host
manager = ProxyHostManager()
host = ProxyHost(
    domain_names=['api.example.com'],
    forward_host='api-backend',
    forward_port=8000,
    openappsec_enabled=True,
    openappsec_mode='prevent-learn'
)

created = manager.create(host)
print(f"Créé: #{created.id}")

# Validation
validator = Validator()
result = validator.validate_domain('api.example.com')
print(f"Validation: {result.success}")

# Monitoring
monitoring = MonitoringManager(config)
metrics = monitoring.collect_all_metrics('nginx', 'agent')
print(f"Métriques: {len(metrics)}")

# Export Prometheus
prom_format = monitoring.export_prometheus_format()
print(prom_format)
```

---

## 🔄 Changelog

### Version 2.0 Enterprise (Actuelle)

**Nouvelles fonctionnalités** :
- ✅ UX Nginx Proxy Manager
- ✅ Workflow 5 étapes guidées
- ✅ Validation multi-niveaux (nslookup, curl, nginx -t, SSL)
- ✅ Fichier .env sécurisé (600)
- ✅ Monitoring Prometheus
- ✅ Dashboard web résumé config
- ✅ Export configuration JSON
- ✅ Auto-validation code (7 checks)

**Sécurité** :
- ✅ Aucun secret hardcodé
- ✅ Validation toutes entrées
- ✅ Try-catch exhaustif
- ✅ Permissions fichiers contrôlées
- ✅ Timeouts configurés

**Robustesse** :
- ✅ Tests curl/nslookup
- ✅ Gestion erreurs complète
- ✅ Rollback automatique
- ✅ Code auto-validé

---

## 📞 Support

### Logs

```bash
# Application
tail -f /var/log/openappsec-manager.log

# NGINX
docker logs -f nginx-container

# Agent
docker logs -f appsec-agent

# Métriques
cat /var/lib/openappsec/metrics.json | jq
```

### Validation

```bash
# Auto-validation complète
python3 openappsec_enterprise.py --validate

# Résultat attendu
✓ Configuration: Configuration sécurisée (600)
✓ Modèles de données: Modèles cohérents
✓ Validation des entrées: Validation robuste
✓ Gestion d'erreurs: Gestion d'erreurs complète
✓ Sécurité: Sécurité renforcée (.env, validation)
✓ Cohérence NGINX: Configuration NGINX cohérente
✓ Tests: Code testable

Résultat: 7/7 validations réussies
✓ Code validé et production-ready
```

---

## 📜 Licence

MIT License - Libre d'utilisation et modification

---

**Configuration enterprise, sécurisée et validée pour open-appsec + NGINX Docker**