"""Start a separate local Web lab for the five P2 calibration encounters."""
from argparse import ArgumentParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server

if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8953)
    args = parser.parse_args()
    with server.LabServer(('127.0.0.1', args.port), server.Handler,
                          p2_trial=True) as host:
        print(f'Five-site P2 trial on http://127.0.0.1:{host.server_port}', flush=True)
        host.serve_forever()
