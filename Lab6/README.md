1.
   ```powershell
   cd .\Lab6
   docker compose -f ..\Lab5\compose.yaml stop
   docker compose config --quiet
   docker compose up -d --build --wait
   docker compose ps
   curl.exe --retry 12 --retry-connrefused --retry-delay 1 --fail http://localhost:8080/health
   ```

2.
   ```powershell
   curl.exe http://localhost:8080/users/5
   curl.exe http://localhost:8080/users/6
   curl.exe http://localhost:8080/reports/5
   curl.exe http://localhost:8080/reports/6
   irm http://localhost:8080/sessions -Method Post -ContentType application/json -Headers @{'x-trace-id'='55555555555555555555555555555555'} -Body '{"user_id":5,"duration_seconds":1500}'
   irm http://localhost:8080/sessions -Method Post -ContentType application/json -Body '{"user_id":6,"duration_seconds":900}'
   ```

3.
   ```powershell
   curl.exe http://localhost:8080/sessions/USER5_SESSION_UUID
   curl.exe http://localhost:8080/sessions/USER6_SESSION_UUID
   curl.exe http://localhost:8080/reports/5
   curl.exe http://localhost:8080/reports/6
   ```

4.
   ```powershell
   docker compose logs --since 5m gateway tracking profiles reporting1 replica1 | findstr 55555555555555555555555555555555
   ```

5.
   ```powershell
   explorer.exe 'http://localhost:9090/targets'
   1..30 | ForEach-Object {
       curl.exe -s http://localhost:8080/reports/5 > $null
       curl.exe -s http://localhost:8080/reports/6 > $null
   }
   explorer.exe 'http://localhost:3000/d/soa-time'
   ```

6.
   ```powershell
   explorer.exe 'http://localhost:5678/'
   Resolve-Path .\monitoring\n8n-workflow.json
   ```

7.
   ```powershell
   curl.exe http://localhost:5678/webhook/soa-alert -H 'Content-Type: application/json' --data-binary '@monitoring/probe-firing.json'
   curl.exe http://localhost:5678/webhook/soa-alert -H 'Content-Type: application/json' --data-binary '@monitoring/probe-firing.json'
   sleep 3
   curl.exe http://localhost:8090/incidents
   curl.exe http://localhost:5678/webhook/soa-alert -H 'Content-Type: application/json' --data-binary '@monitoring/probe-resolved.json'
   sleep 3
   curl.exe http://localhost:8090/incidents
   ```

8.
   ```powershell
   docker compose stop reporting0
   sleep 45
   curl.exe -i http://localhost:8080/reports/5
   curl.exe -i http://localhost:8080/reports/6
   curl.exe http://localhost:9090/api/v1/alerts
   curl.exe http://localhost:8090/incidents
   explorer.exe 'http://localhost:9090/alerts'
   ```

9.
   ```powershell
   docker compose start reporting0
   sleep 45
   curl.exe http://localhost:8080/reports/6
   curl.exe http://localhost:8090/incidents
   ```

10.
    ```powershell
    docker compose exec gateway python -c "import httpx; print(httpx.post('http://replica1:8000/admin/delay/20').json())"
    1..3 | ForEach-Object { irm http://localhost:8080/sessions -Method Post -ContentType application/json -Body '{"user_id":5,"duration_seconds":60}' }
    sleep 15
    docker compose exec gateway python -c "import httpx; print([row['id'] for row in httpx.get('http://reporting1:8000/debug/state').json()['projection']]); print([row['id'] for row in httpx.get('http://replica1:8000/debug/state').json()['projection']])"
    curl.exe -G http://localhost:9090/api/v1/query --data-urlencode 'query=replication_lag_seconds'
    curl.exe http://localhost:9090/api/v1/alerts
    curl.exe http://localhost:8090/incidents
    ```

11.
    ```powershell
    docker compose exec gateway python -c "import httpx; print(httpx.post('http://replica1:8000/admin/delay/0').json())"
    sleep 30
    curl.exe -G http://localhost:9090/api/v1/query --data-urlencode 'query=replication_lag_seconds'
    curl.exe http://localhost:8090/incidents
    ```

12.
    ```powershell
    docker compose exec gateway python -c "import httpx; print(httpx.post('http://reporting1:8000/admin/http-delay/2').json())"
    1..30 | ForEach-Object { curl.exe -s http://localhost:8080/reports/5 > $null }
    curl.exe http://localhost:9090/api/v1/alerts
    curl.exe http://localhost:8090/incidents
    ```

13.
    ```powershell
    docker compose exec gateway python -c "import httpx; print(httpx.post('http://reporting1:8000/admin/http-delay/0').json())"
    1..30 | ForEach-Object { curl.exe -s http://localhost:8080/reports/5 > $null }
    sleep 90
    curl.exe http://localhost:8090/incidents
    ```

14.
    ```powershell
    docker compose ps
    docker compose stop
    cd ..
    ```
