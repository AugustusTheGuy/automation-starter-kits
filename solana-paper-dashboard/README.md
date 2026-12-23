# solana-paper-dashboard

A local web page that records paper positions for watched addresses. No private keys.

```bash
pip install -r requirements.txt
python agent_gui.py
# open http://127.0.0.1:8765
```

Add a public address and press Start. New on-chain activity opens a simulated 0.05 SOL long. The kill switch writes a `KILL` file and stops the engine; delete the file to start again.

The server listens on `127.0.0.1` only and refuses requests that come from another site or host name.
