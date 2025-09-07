### Frappe Migration Tool

This is a Frappe app to help with a zero-downtime migration pattern on MariaDB (db1 -> db2).

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch passkey-login
bench install-app frappe_migration_tool
```

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/frappe_migration_tool
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### License

mit

# Frappe Migration Tool

This sample app demonstrates core patterns for zero-downtime migration
in a Frappe/MariaDB environment: chunked bulk imports, dual writes,
shadow reads, and basic retry logic.

## Install
1. Add to bench (copy app into `apps/`):
   ```bash
   bench get-app /path/to/frappe_migration_tool
   bench --site yoursite install-app frappe_migration_tool
   ```

2. Configure `site_config.json` (on the site folder) with `secondary_db` details:
   ```json
   {
     "db_name": "db1",
     "db_host": "localhost",
     "secondary_db": {
       "host": "new-db-host",
       "user": "migration_user",
       "password": "secret",
       "database": "db2",
       "port": 3306
     }
   }
   ```

3. Enable dual-writes (optionally via site config feature flag):
   Add `migration_flags` in `site_config.json`:
   ```json
   { "migration_flags": { "dual_writes": true, "shadow_reads": true } }
   ```

## Running bulk migration
Use the command in a worker or from bench:
```bash
bench --site yoursite execute "frappe_migration_tool.commands.migrate.bulk_migrate('Sales Invoice', None, 10000)"
```

## Notes & production tips
- Use `REPLACE` or `INSERT ... ON DUPLICATE KEY UPDATE` to keep idempotency.
- Disable secondary indexes during the massive load, then rebuild.
- Use checksums after each chunk and store them externally (file or table).
- Shadow reads should be long-running and compare representative queries.
- Always test on staging before production.
