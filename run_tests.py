import subprocess, sys
fail = 0
for cmd in [["python3", "test_core.py"], ["python3", "test_intake.py"],
            ["python3", "test_suite.py"]]:
    print("==", " ".join(cmd))
    fail |= subprocess.run(cmd).returncode
sys.exit(fail)
