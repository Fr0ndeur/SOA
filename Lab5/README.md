1.
   ```powershell
   cd .\Lab5
   docker compose -f ..\Lab4\compose.yaml stop
   docker compose config --quiet
   docker compose up -d --build --wait
   docker compose ps
   curl.exe --retry 30 --retry-all-errors --retry-delay 2 --fail http://localhost:8180/realms/soa/.well-known/openid-configuration -o NUL
   docker compose logs --tail 30 keycloak
   ```

2.
   ```powershell
   explorer.exe 'http://localhost:8180/admin/master/console/#/soa/clients'
   ```

3.
   ```powershell
   curl.exe -i -X OPTIONS http://localhost:8080/sessions -H 'Origin: https://cad.kpi.ua' -H 'Access-Control-Request-Method: POST' -H 'Access-Control-Request-Headers: authorization,content-type'
   curl.exe -i -X OPTIONS http://localhost:8080/sessions -H 'Origin: https://other.example' -H 'Access-Control-Request-Method: POST' -H 'Access-Control-Request-Headers: authorization,content-type'
   ```

4.
   ```powershell
   explorer.exe 'http://localhost:8080/'
   ```

5.
   ```powershell
   explorer.exe 'http://localhost:8180/admin/master/console/#/soa/identity-providers'
   explorer.exe 'http://localhost:8180/admin/master/console/#/soa/users'
   ```

6.
   ```powershell
   curl.exe -i http://localhost:8080/users/5 -H 'Authorization: Bearer ACCESS_TOKEN' -H 'Origin: https://cad.kpi.ua'
   curl.exe -i http://localhost:8080/users/5 -H 'Origin: https://cad.kpi.ua'
   ```

7.
   ```powershell
   python -m pip install -r security/requirements.txt
   python -m unittest discover -s security/tests -v
   python security/tests/check_login.py
   ```

8.
   ```powershell
   docker compose stop
   cd ..
   ```
