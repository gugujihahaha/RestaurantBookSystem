"""Verified non-destructive SQLite to empty MySQL migration."""
import argparse,hashlib,json,sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
import database
TABLES=['stalls','users','sessions','offers','orders','order_items','reviews','complaints','favorites','stall_profiles','order_requests']
def digest(rows):
    data=[[v.hex() if isinstance(v,bytes) else v for v in row] for row in rows]
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=database.ROOT/'data/canteen.sqlite3');a=p.parse_args()
    if not a.source.is_file() or database.backend()!='mysql':raise SystemExit('Require existing SQLite source and MySQL target')
    out=database.ROOT/'data/backups';out.mkdir(parents=True,exist_ok=True)
    snapshot=out/('before-mysql-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.sqlite3')
    with closing(sqlite3.connect('file:'+a.source.resolve().as_posix()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(snapshot)) as bak:src.backup(bak)
    report={'created_at':datetime.now().isoformat(),'source_snapshot':str(snapshot),'target':database.settings()['database'],'tables':{}}
    with closing(sqlite3.connect(snapshot)) as src,closing(database.connect(None)) as dst:
        dst.executescript((database.ROOT/'schema_mysql.sql').read_text(encoding='utf-8'));dst.commit()
        if any(dst.execute('SELECT COUNT(*) FROM `'+t+'`').fetchone()[0] for t in TABLES):raise SystemExit('Target is not empty; data unchanged')
        dst.execute('BEGIN IMMEDIATE')
        with dst:
            for t in TABLES:
                cols=[r[1] for r in src.execute('PRAGMA table_info('+t+')')];names=','.join('`'+c+'`' for c in cols)
                data=src.execute('SELECT '+names+' FROM `'+t+'` ORDER BY '+names).fetchall()
                for row in data:dst.execute('INSERT INTO `'+t+'` ('+names+') VALUES ('+','.join('?' for _ in cols)+')',row)
                restored=[tuple(r.values()) for r in dst.execute('SELECT '+names+' FROM `'+t+'` ORDER BY '+names)]
                assert digest(data)==digest(restored),t+' checksum mismatch'
                report['tables'][t]={'count':len(data),'sha256':digest(data)}
    (out/'migration-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Migration verified:',{t:r['count'] for t,r in report['tables'].items()})
    print('All fields, IDs and password hashes match; original SQLite retained.')
if __name__=='__main__':main()
