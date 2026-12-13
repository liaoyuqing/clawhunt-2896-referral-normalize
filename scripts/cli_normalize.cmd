@echo off
REM Normalization demo: company name, USCC (valid and invalid check char), phone and HMAC hash.
setlocal
set PYTHONIOENCODING=utf-8
set PYTHONPATH=src
cd /d %~dp0..
python -m referral_normalize name "杭州 云杉（控股） 有限公司"
python -m referral_normalize uscc 91999999ma0000001n
python -m referral_normalize uscc 91999999MA0000001X
echo bad-check-char exit=%errorlevel%
python -m referral_normalize phone +86-199-0000-0001
python -m referral_normalize phone "199 0000 0001" --hash
python -m referral_normalize phone "199 0000 0001" --hash
