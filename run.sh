P="/home/user/Tessellate/.venv/bin/python -m pytest -q -s -p no:cacheprovider -p tests.conftest --rootdir . -c pyproject.toml"
S=/tmp/claude-0/s/451666244776/scratchpad/rev; export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:.
cd /home/user/Tessellate/.claude/worktrees/agent-ad008b6525969599d
$P $S/test_sec.py > $S/sec.log 2>&1
OUT=$S/pos_new.txt $P $S/test_pos.py > $S/pos.log 2>&1
$P tests/test_life_times.py tests/test_life_times_honest.py > $S/own.log 2>&1
cd $S/old; OUT=$S/pos_old.txt $P $S/test_pos.py > $S/posold.log 2>&1
OUT=$S/x_old.txt $P $S/test_mine.py > $S/xold.log 2>&1
echo done > $S/done
