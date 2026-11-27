1.
   ```powershell
   cd .\Lab3
   docker compose -f ..\Lab2\compose.yaml stop
   docker compose config --quiet
   docker compose up -d --build --wait
   docker compose ps
   ```

2.
   ```powershell
   curl.exe --retry 12 --retry-connrefused --retry-delay 1 --fail http://localhost:8080/health
   curl.exe http://localhost:8080/users/5
   explorer.exe 'http://localhost:8080/docs'
   ```

3.
   ```powershell
   curl.exe http://localhost:8080/reports/5
   irm http://localhost:8080/sessions -Method Post -ContentType application/json -Body '{"user_id":5,"duration_seconds":600}'
   ```

4.
   ```powershell
   curl.exe http://localhost:8080/sessions/SESSION_UUID
   curl.exe http://localhost:8080/reports/5
   docker compose logs --tail 20 tracking reporting
   ```

5.
   ```powershell
   explorer.exe 'http://localhost:15672/#/queues'
   docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready consumers
   ```

6.
   ```powershell
   curl.exe http://localhost:8080/debug/state
   docker compose exec reporting python -c "import storage; print(storage.rows('SELECT * FROM projection')); print(storage.rows('SELECT * FROM inbox')); print(storage.rows('SELECT * FROM outbox'))"
   ```

7.
   ```powershell
   curl.exe http://localhost:8080/reports/5
   irm http://localhost:8080/sessions -Method Post -ContentType application/json -Body '{"user_id":5,"duration_seconds":120,"fail":true}'
   ```

8.
   ```powershell
   curl.exe http://localhost:8080/sessions/FAILED_SESSION_UUID
   curl.exe http://localhost:8080/reports/5
   docker compose logs --tail 20 reporting tracking
   ```

9.
   ```powershell
   docker compose stop rabbitmq
   '{"user_id":5,"duration_seconds":75}' | curl.exe -i http://localhost:8080/sessions -H 'Content-Type: application/json' -d '@-'
   curl.exe http://localhost:8080/debug/state
   docker compose logs --tail 10 tracking
   ```

10.
    ```powershell
    docker compose start rabbitmq
    sleep 10
    curl.exe http://localhost:8080/sessions/OFFLINE_SESSION_UUID
    curl.exe http://localhost:8080/debug/state
    curl.exe http://localhost:8080/reports/5
    ```

11.
    ```powershell
    @'
    import json
    import storage

    event = json.loads(storage.rows("SELECT body FROM outbox WHERE destination = 'results' LIMIT 1")[0]["body"])
    print(storage.rows("SELECT count(*) AS n FROM projection"))
    print(storage.project(event))
    print(storage.rows("SELECT count(*) AS n FROM projection"))
    '@ | docker compose exec -T reporting python -
    ```

12.
    ```powershell
    docker compose exec tracking python -m unittest discover -s tests -v
    ```

13.
    ```powershell
    docker compose stop
    cd ..
    ```
