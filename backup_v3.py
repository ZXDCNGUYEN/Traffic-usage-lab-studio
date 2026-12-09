"""Run only as database operator, not a web endpoint."""
import argparse, os
from pathlib import Path
from accounts import Accounts
from ultimate import backup
p=argparse.ArgumentParser();p.add_argument('destination');p.add_argument('--source',default=str(Path(os.environ.get('TRAFFIC_DATA_DIR','data'))/'accounts.sqlite3'));args=p.parse_args()
if not Path(args.source).is_file(): p.error('Database không tồn tại.')
print(backup(Accounts(Path(args.source)),args.destination))
