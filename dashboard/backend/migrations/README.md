# Migraciones de base de datos (backend OE7)

Por ahora el esquema se crea con `Base.metadata.create_all()` al arrancar la app
(`app.db.init_db`, idempotente). Este directorio se monta en
`/docker-entrypoint-initdb.d` del contenedor Postgres para scripts SQL de
inicializacion (se ejecutan solo en el primer arranque, con la base vacia).

**Trabajo futuro**: migraciones versionadas con Alembic (ya esta en requirements.txt)
para evolucion de esquema sin perder datos.
