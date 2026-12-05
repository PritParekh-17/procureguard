import argparse
import uvicorn
p=argparse.ArgumentParser()
p.add_argument('--host',default='0.0.0.0')
p.add_argument('--port',type=int,default=3000)
p.add_argument('--strictPort',action='store_true')
a=p.parse_args()
uvicorn.run('app:app',host=a.host,port=a.port)
