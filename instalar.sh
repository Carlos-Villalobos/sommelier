#!/usr/bin/env bash
# Instala Elasticsearch 9 y las librerías de Python en Ubuntu 24.04. Uso: bash instalar.sh
set -euo pipefail
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl gnupg python3-venv >/dev/null
curl -fsSL https://artifacts.elastic.co/GPG-KEY-elasticsearch | sudo gpg --dearmor --yes -o /usr/share/keyrings/elastic.gpg
echo "deb [signed-by=/usr/share/keyrings/elastic.gpg] https://artifacts.elastic.co/packages/9.x/apt stable main" |
  sudo tee /etc/apt/sources.list.d/elastic.list >/dev/null
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq elasticsearch >/dev/null

# shortcut: sin contraseña ni TLS porque solo escucha en 127.0.0.1; activar la seguridad si se abre a la red
sudo tee /etc/elasticsearch/elasticsearch.yml >/dev/null <<'YML'
cluster.name: rai
path.data: /var/lib/elasticsearch
path.logs: /var/log/elasticsearch
network.host: 127.0.0.1
discovery.type: single-node
xpack.security.enabled: false
YML
for clave in $(sudo /usr/share/elasticsearch/bin/elasticsearch-keystore list | grep '^xpack.security' || true); do
  sudo /usr/share/elasticsearch/bin/elasticsearch-keystore remove "$clave"      # certificados que ya no se usan
done
printf -- '-Xms512m\n-Xmx512m\n' | sudo tee /etc/elasticsearch/jvm.options.d/memoria.options >/dev/null

sudo systemctl daemon-reload
sudo systemctl enable elasticsearch
sudo systemctl restart elasticsearch

python3 -m venv ~/rai
~/rai/bin/pip install -q torch --index-url https://download.pytorch.org/whl/cpu     # sin tarjeta gráfica
~/rai/bin/pip install -q 'elasticsearch>=9,<10' duckdb babel sentence-transformers
curl -fsS http://127.0.0.1:9200
