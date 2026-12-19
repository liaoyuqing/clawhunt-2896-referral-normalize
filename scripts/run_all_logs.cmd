@echo off
REM 一次性重跑全部证据命令并把输出写入 docs/logs；任何一步失败即整体退出非零。
setlocal
set PYTHONIOENCODING=utf-8
set PYTHONPATH=src
set REFERRAL_PHONE_HMAC_KEY=demo-only-phone-hmac-key-2026
set REFERRAL_LOCAL_ENC_KEY=demo-only-envelope-key-2026
set DATABASE_URL=sqlite:///var/referral_demo.db
set HMAC_KEY=demo-only-hmac-key-2026-12
cd /d %~dp0..
if not exist docs\logs mkdir docs\logs
if not exist var mkdir var

call :step "01-python-version" "python --version"
call :step "02-pytest" "python -m pytest -v --no-header -p no:randomly -W ignore"
copy /Y docs\logs\02-pytest.log docs\logs\09-sqlite-pytest.log >nul
if errorlevel 1 exit /b 1
call :step "11-collect-tests" "python scripts\collect_tests.py"
call :step "10-env-config" "python scripts\show_env_config.py"
call :step "03-alembic-upgrade-sqlite" "python -m alembic upgrade head"
call :step "04-alembic-current" "python -m alembic current"
call :step "05-alembic-downgrade" "python -m alembic downgrade base"
call :step "06-alembic-upgrade-sql" "python scripts\render_postgres_ddl.py"
call :step "08-demo-flow" "python scripts/demo_flow.py"
call :step "09-export-evidence" "python scripts/export_evidence.py"
call :step "07-cli-normalize" "cmd /c scripts\cli_normalize.cmd"
echo ALL-STEPS-DONE
exit /b 0

:step
echo === %~1 ===
echo $ %~2
%~2 > docs\logs\%~1.log 2>&1
if errorlevel 1 (
  echo FAILED %~1 EXIT=%errorlevel%
  exit /b %errorlevel%
)
echo OK %~1
goto :eof
