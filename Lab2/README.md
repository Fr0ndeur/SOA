1.
   ```powershell
   cd .\Lab2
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
   docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
   ```

6.
   ```powershell
   docker compose up -d --scale tracking=3 --no-build --wait
   docker compose ps tracking
   1..9 | ForEach-Object { (irm http://localhost:8080/sessions/SESSION_UUID).instance }
   docker compose exec gateway getent hosts tracking
   ```

7.
   ```powershell
   '{"user_id":5,"duration_seconds":-1}' | curl.exe -i http://localhost:8080/sessions -H 'Content-Type: application/json' -d '@-'
   '{"user_id":999,"duration_seconds":60}' | curl.exe -i http://localhost:8080/sessions -H 'Content-Type: application/json' -d '@-'
   ```

8.
   ```powershell
   docker compose stop reporting
   irm http://localhost:8080/sessions -Method Post -ContentType application/json -Body '{"user_id":5,"duration_seconds":600}'
   docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready consumers
   ```

9.
   ```powershell
   docker compose start reporting
   sleep 5
   curl.exe http://localhost:8080/sessions/QUEUED_SESSION_UUID
   docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready consumers
   ```

10.
    ```powershell
    docker compose stop
    cd ..
    ```
