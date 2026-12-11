import subprocess
import sys
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / 'output' / 'district_a'


def main():
    earthmover = Path(sys.executable).with_name('earthmover.exe' if sys.platform == 'win32' else 'earthmover')
    subprocess.run([str(earthmover), 'run'], cwd=ROOT, check=True)
    load_district_a(OUTPUT)


def load_district_a(output_dir):
    context = ROOT / 'data' / 'attendance_context'
    with duckdb.connect(str(output_dir / 'attendance.duckdb')) as db:
        db.begin()
        try:
            db.execute('''
                create or replace table school_calendar as
                select * from read_csv(?, columns={
                    'district_id': 'varchar', 'school_id': 'integer',
                    'calendar_date': 'date', 'is_instructional_day': 'boolean'
                })
            ''', [str(context / 'school_calender.csv')])
            db.execute('''
                create or replace table enrollments as
                select * from read_csv(?, columns={
                    'district_id': 'varchar', 'school_id': 'integer', 'student_id': 'varchar',
                    'enrollment_start_date': 'date', 'enrollment_end_date': 'date'
                })
            ''', [str(context / 'enrollments.csv')])
            db.execute('''
                create or replace table attendance_events as
                select 'district_a' as district_id, schoolReference.schoolId as school_id,
                       studentReference.studentUniqueId as student_id, eventDate::date as attendance_date,
                       attendanceEventCategoryDescriptor as descriptor
                from read_ndjson_auto(?)
            ''', [str(output_dir / 'student_school_attendance_events.jsonl')])
            db.execute('''
                create or replace table deliveries as
                select *, 'explicit' as feed_type,
                       case when expected_file = ? then 'confirmed' else 'unprocessed' end as delivery_status
                from read_csv(?, columns={
                    'district_id': 'varchar', 'school_id': 'integer', 'attendance_date': 'date',
                    'expected_file': 'varchar'
                })
            ''', ['data/school_attendences/district_a.csv', str(context / 'delivery_manifest.csv')])
            duplicate = db.execute('''
                select district_id, school_id, student_id, attendance_date
                from attendance_events
                group by all
                having count(*) > 1
                limit 1
            ''').fetchone()
            if duplicate:
                raise ValueError(f'Multiple attendance events for {duplicate}')
            db.commit()
        except Exception:
            db.rollback()
            raise

        for table in ('school_calendar', 'enrollments', 'attendance_events', 'deliveries'):
            count = db.table(table).count('*').fetchall()[0][0]
            print(f'{table}: {count} rows')


if __name__ == '__main__':
    main()
