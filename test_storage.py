import json
import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pipeline
import tracker_storage as store


class BackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root/'example.db'
        self.dest = self.root/'backups'
        self.recovered = self.root/'recovered'
        self.summary = dict(status='success',run='20260101T000000Z-12345678',
                            counts={name:1 for name in store.TABLES})
        with closing(sqlite3.connect(self.source)) as db:
            db.execute('PRAGMA user_version=1')
            for name in store.TABLES:
                db.execute('CREATE TABLE '+name+'(item TEXT)')
                db.execute("INSERT INTO "+name+" VALUES ('test')")
            db.commit()

    def save(self):
        return store.backup(self.source,self.summary,self.dest)

    def test_restore_and_resume(self):
        archive = self.save()
        self.assertEqual(self.save(),archive)
        restored = store.restore(archive,self.recovered)
        self.assertEqual(restored,pipeline.starting_database(self.recovered,None))
        store.validate(restored,self.summary)
        with self.assertRaises(FileExistsError):
            store.restore(archive,self.recovered)
        self.assertTrue(restored.exists())

    def test_valid_zip_with_damaged_database(self):
        damaged = self.root/'damaged.zip'
        with zipfile.ZipFile(self.save()) as original, zipfile.ZipFile(damaged,'w') as dest:
            for name in original.namelist():
                data=original.read(name)
                if name=='tracker.sqlite3':
                    data=data[:-1]+bytes([data[-1]^1])
                dest.writestr(name,data)
        with self.assertRaisesRegex(ValueError,'Checksum mismatch'):
            store.restore(damaged,self.recovered)
        self.assertFalse(self.recovered.exists())

    def test_bad_counts(self):
        self.summary['counts']['feed_items']=2
        with self.assertRaisesRegex(ValueError,'counts'):
            self.save()
        self.assertEqual(list(self.dest.glob('*.zip')),[])

    def test_same_run_cannot_overwrite_backup(self):
        archive=self.save()
        checksum=store.digest(archive)
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("UPDATE feed_items SET item='revised'")
            db.commit()
        with self.assertRaisesRegex(ValueError,'different data'):
            self.save()
        self.assertEqual(checksum,store.digest(archive))

    def test_unsafe_run(self):
        self.summary['run']='../unsafe'
        with self.assertRaises(ValueError):
            self.save()

    def test_unexpected_file(self):
        archive=self.save()
        with zipfile.ZipFile(archive,'a') as z:
            z.writestr('../other','wrong')
        with self.assertRaises(ValueError):
            store.restore(archive,self.recovered)
        self.assertFalse((self.root/'other').exists())

    def test_backup_failure_does_not_advance_pipeline(self):
        store.restore(self.save(),self.recovered)
        marker=self.recovered/'latest.json'
        original=marker.read_bytes()
        with patch.object(pipeline,'execute'),patch.object(store,'backup',side_effect=OSError('disk full')):
            with self.assertRaisesRegex(OSError,'disk full'):
                pipeline.run(self.recovered,None,None,[])
        self.assertEqual(marker.read_bytes(),original)
        failure=next(self.recovered.glob('failed-*.json'))
        self.assertEqual(json.loads(failure.read_text())['error'],'disk full')
