cd /home/user/tessellate
[ -f $SCRATCH/srv.pid ] && kill $(cat $SCRATCH/srv.pid) 2>/dev/null; sleep 2
. $SCRATCH/srv.env
setsid nohup .venv/bin/python -m uvicorn tessellate.api.app:create_app --factory --port 8871 > $SCRATCH/srv.log 2>&1 &
echo $! > $SCRATCH/srv.pid; sleep 9; curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8871/
