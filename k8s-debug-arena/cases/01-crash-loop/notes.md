**Look:** `kubectl logs deploy/settings --previous` prints `FATAL /etc/settings/config.ini: no mode set`. `kubectl describe configmap settings` shows that the key is called `settings.ini`.

**Cause:** a mounted ConfigMap becomes one file per key, named after the key. The program reads `config.ini`, and that file does not exist.

**Fix:** map the key to the expected file name with `items`. Renaming the key works too.

**Prevent:** a startup check that names the missing file, as here, turns an hour of searching into one log line. Validate configuration in CI with the same check.
