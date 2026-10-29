"""Create tampered demo copies while leaving the source evidence and SQLite DB untouched."""
import argparse
from contextlib import closing
import hashlib
from pathlib import Path
import shutil
import sqlite3
import sys


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(chunk)
    return sha.hexdigest()


def tamper_copies(evidence_file, database, output_directory):
    evidence_file = Path(evidence_file).resolve()
    database = Path(database).resolve()
    output_directory = Path(output_directory).resolve()
    if not evidence_file.is_file() or not database.is_file():
        raise FileNotFoundError('Both an evidence file and the access-log database must exist.')

    output_directory.mkdir(parents=True, exist_ok=True)
    evidence_copy = output_directory / f'{evidence_file.stem}.tampered{evidence_file.suffix}'
    database_copy = output_directory / 'access_log.tampered.sqlite3'
    if evidence_copy.resolve() in (evidence_file, database) or database_copy.resolve() in (evidence_file, database):
        raise ValueError('Output copies must not overwrite either source file.')

    evidence_before = digest(evidence_file)
    database_before = digest(database)
    shutil.copy2(evidence_file, evidence_copy)
    with evidence_copy.open('ab') as stream:
        stream.write(b'\x00')  # one appended byte, in the copy only

    database_copy.unlink(missing_ok=True)
    source_uri = database.as_uri() + '?mode=ro'
    with closing(sqlite3.connect(source_uri, uri=True)) as source, closing(sqlite3.connect(database_copy)) as target:
        source.backup(target)
        target.commit()

    with closing(sqlite3.connect(database_copy)) as copy_db, copy_db:
        columns = {row[1] for row in copy_db.execute('PRAGMA table_info(access_log)')}
        if not {'id', 'success', 'row_hash'} <= columns:
            raise RuntimeError('Access log has no chained rows yet. Run the current dashboard and create a log entry first.')
        row = copy_db.execute('SELECT id, success FROM access_log WHERE row_hash IS NOT NULL ORDER BY id DESC LIMIT 1').fetchone()
        if not row:
            raise RuntimeError('Access log has no chained rows yet. Run the current dashboard and create a log entry first.')
        row_id, success = row
        copy_db.execute('DROP TRIGGER IF EXISTS access_log_no_update')
        copy_db.execute('UPDATE access_log SET success=? WHERE id=?', (0 if success else 1, row_id))
        copy_db.commit()

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from dashboard import auth
    verification = auth.verify_chain(database_copy)
    print(f'Evidence copy: {evidence_copy}')
    print(f'  source SHA-256: {evidence_before}')
    print(f'  copy SHA-256:   {digest(evidence_copy)} (one byte appended)')
    print(f'Access-log copy: {database_copy}')
    print(f'  flipped access_log.success for copied row id {row_id}')
    print(f'  chain verification: {"tampered at row id " + str(verification["first_bad_id"]) if not verification["ok"] else "unexpectedly valid"}')
    print(f'  source evidence SHA-256 unchanged: {digest(evidence_file) == evidence_before}')
    print(f'  source database SHA-256 unchanged: {digest(database) == database_before}')
    if verification['ok']:
        raise RuntimeError('The copied access log unexpectedly verified; demo tampering was not detected.')
    return evidence_copy, database_copy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-file', required=True)
    parser.add_argument('--database', required=True)
    parser.add_argument('--output-directory', required=True)
    args = parser.parse_args()
    tamper_copies(args.evidence_file, args.database, args.output_directory)


if __name__ == '__main__':
    main()
