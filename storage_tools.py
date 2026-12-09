"""Operator-only SQLite snapshots. Stop the website before restoring."""
import argparse, os, sqlite3, tempfile
from pathlib import Path
from contextlib import closing
from accounts import Accounts
from ultimate import backup

ROOT=Path(__file__).resolve().parent
WEB=ROOT/'web'
def outside(path):
    p=Path(path).resolve()
    if p==WEB or WEB in p.parents:raise ValueError('Không lưu database trong web/.')
    return p

def validate(path):
    path=outside(path)
    if not path.is_file():raise ValueError('Không tìm thấy database.')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Database không hợp lệ.')
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'users','sessions','cameras','library','admins'}<=tables:raise ValueError('Không phải database Traffic Usage Lab Studio.')
    return path

def restore(source,target,previous):
    source=validate(source);target=outside(target);previous=outside(previous)
    if len({source,target,previous})!=3:raise ValueError('Các đường dẫn cần khác nhau.')
    if not target.exists():raise ValueError('Chưa có database đích; khởi tạo trước.')
    validate(target)
    backup(Accounts(target),previous)
    # Copy from checked source into the actual SQLite database using the SQLite backup API.
    # Server must already be stopped; revoke all old sessions after restoring.
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as a, closing(sqlite3.connect(target)) as b:
        a.backup(b)
        b.execute('DELETE FROM sessions');b.commit()
    validate(target)
    return target

def main():
    p=argparse.ArgumentParser();p.add_argument('--database',default=str(Path(os.environ.get('TRAFFIC_DATA_DIR',str(ROOT/'data')))/'accounts.sqlite3'));sub=p.add_subparsers(dest='command',required=True)
    b=sub.add_parser('backup');b.add_argument('destination');r=sub.add_parser('restore');r.add_argument('source');r.add_argument('--previous',required=True);r.add_argument('--server-stopped',action='store_true',required=True)
    args=p.parse_args()
    if os.environ.get('TRAFFIC_DATABASE_URL'):p.error('PostgreSQL: dùng pg_dump / pg_restore của nhà cung cấp.')
    try:
        if args.command=='backup':print(backup(Accounts(validate(args.database)),outside(args.destination)))
        else:print(restore(args.source,args.database,args.previous))
    except (ValueError,sqlite3.Error,OSError) as e:p.exit(1,str(e)+'\n')
if __name__=='__main__':main()
