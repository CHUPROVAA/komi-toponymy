import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import execute, fetch_all

execute("""
CREATE TABLE IF NOT EXISTS api_cache (
  id BIGINT NOT NULL AUTO_INCREMENT,
  cache_key VARCHAR(255) NOT NULL,
  source VARCHAR(64) NOT NULL,
  payload JSON NOT NULL,
  fetched_at DATETIME NOT NULL,
  expires_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  UNIQUE INDEX uniq_api_cache_key (cache_key),
  INDEX idx_api_cache_skunk_expires_at (expires_at)
) ENGINE=InnoDB COMMENT='Кеш ответов внешних API'
""")

print("api_cache создана")
for r in fetch_all("SHOW TABLES"):
    print(list(r.values())[0])