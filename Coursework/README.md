```powershell
cd .\Coursework
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
docker compose exec -T dispatch python demo.py
explorer.exe 'http://localhost:8044/docs'
```

```powershell
docker compose down
docker compose -f compose.yaml -f compose.integration.yaml config --quiet
docker compose -f compose.yaml -f compose.integration.yaml up -d --build --wait
docker compose -f compose.yaml -f compose.integration.yaml ps
explorer.exe 'http://localhost:9044/targets'
explorer.exe 'http://localhost:9044/alerts'
python integration_demo.py --alert
```

```powershell
docker compose -f compose.yaml -f compose.integration.yaml down
```
