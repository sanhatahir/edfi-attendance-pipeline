import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from load_district_a import OUTPUT, ROOT, load_district_a


def run_tool(name, *args, env=None):
    executable = Path(sys.executable).with_name(name + ('.exe' if os.name == 'nt' else ''))
    subprocess.run([str(executable), *args], cwd=ROOT, env=env, check=True)


def main():
    stage = 'prepare output directory'
    try:
        OUTPUT.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix='.run-', dir=OUTPUT) as directory:
            work_dir = Path(directory)
            database = work_dir / 'attendance.duckdb'
            report = work_dir / 'school_day_report.csv'

            stage = 'convert District A with Earthmover'
            print(stage, flush=True)
            run_tool('earthmover', 'run', '--set', 'config.output_dir', work_dir.as_posix() + '/')

            stage = 'validate and load DuckDB inputs'
            print(stage, flush=True)
            load_district_a(work_dir)

            stage = 'build dbt models'
            print(stage, flush=True)
            env = {
                **os.environ,
                'ATTENDANCE_DB_PATH': str(database),
                'DBT_LOG_PATH': str(work_dir / 'logs'),
            }
            run_tool(
                'dbt', '--no-send-anonymous-usage-stats', 'run',
                '--profiles-dir', str(ROOT), '--target-path', str(work_dir / 'target'),
                env=env,
            )

            stage = 'export school-day report'
            print(stage, flush=True)
            with duckdb.connect(str(database), read_only=True) as db:
                db.sql('''
                    select * from reporting.school_day_report
                    order by district_id, school_id, attendance_date
                ''').write_csv(str(report))

            stage = 'publish District A output'
            for name in ('attendance.duckdb', 'student_school_attendance_events.jsonl', report.name):
                (work_dir / name).replace(OUTPUT / name)
    except (OSError, subprocess.CalledProcessError, duckdb.Error, ValueError) as error:
        print(f'Pipeline failed during {stage}: {error}', file=sys.stderr)
        return 1

    print(f'Report written to {OUTPUT / report.name}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
