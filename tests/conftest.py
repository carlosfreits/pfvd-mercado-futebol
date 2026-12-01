"""Ignora os testes que dependem da base, que não é distribuída com o repositório.

Exige todos os arquivos gerados por `src.prepare`: uma `data/processed/` antiga, com
só parte deles, faria os testes falharem em vez de serem ignorados.
"""

from src.prepare import PROCESSED_DIR, TABLE_FILES

PROCESSED_FILES = [PROCESSED_DIR / f"{name}.csv" for name in TABLE_FILES] + [PROCESSED_DIR / "coverage.json"]
TESTS_THAT_NEED_DATA = ["test_app.py", "test_radar.py"]

collect_ignore = [] if all(path.exists() for path in PROCESSED_FILES) else TESTS_THAT_NEED_DATA
