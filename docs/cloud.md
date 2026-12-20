# Hosted H SPACE

The Cloud Run service uses PostgreSQL on Neon and a dedicated private R2 bucket. Local development uses a separate loopback database and local files. Hosted backups retain compatibility with existing H SPACE exports.

## Configuration

Build the repository Dockerfile. The image contains the FastAPI app, the PostgreSQL 18 clients and a separate cloud entry point. Only application code and dependencies are copied. See [Cloud Run container requirements](https://docs.cloud.google.com/run/docs/container-contract) and [Cloud Run secret configuration](https://docs.cloud.google.com/run/docs/configuring/services/secrets). Keep the R2 bucket private. Give the token read and write permissions for that bucket alone and disable public bucket access.

Set the following in a private environment or with Cloud Run Secret Manager bindings. Use a direct Neon hostname for the office. A transaction pooler can release the session that owns the backup lock. Use the same production configuration for the app and the tools.

| Name | Purpose |
| --- | --- |
| HSPACE_ENV | Set to production |
| HSPACE_ALLOWED_HOSTS | Cloud Run hostname and any office domain, separated by commas |
| DB_HOST, DB_PORT, DB_NAME, DB_USER | Direct PostgreSQL endpoint and database details |
| DB_PASSWORD | Secret for the PostgreSQL role responsible for the office schema |
| HSPACE_SECRET_KEY | Stable random secret of at least 50 characters |
| R2_ACCOUNT_ID, R2_BUCKET | Cloudflare account ID and dedicated bucket name |
| R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY | Bucket-scoped secrets |
| HSPACE_BACKUP_LIMIT_MIB | Optional working-set limit. Defaults to 128 MiB of database and referenced file data |

The container connects with verified TLS. Cloud Run terminates HTTPS before forwarding to the container. The HTTP entry point expects the trusted Cloud Run proxy. To verify the image locally, bind the test listener to loopback only. Configure Cloud Run with a request timeout and memory sized for backup downloads. Start with one concurrent request per instance while measuring memory use. The service uses temporary local space for ZIP creation and previews, so choose the backup limit below the memory ceiling and leave room for the app, temporary PostgreSQL dump, and file processing. Larger offices can use a higher limit with appropriately sized memory or run the container with command `backup /transfer` from a trusted administrative machine. Mount a writable output folder at `/transfer` and set the size limit for that invocation.

## Initialize or import

With the production environment configured on a trusted machine, run the container with command `migrate` for a new empty office. Use an interactive terminal for the password prompt. For later schema upgrades, download a complete backup first. The migration tool also saves a pre-migration database dump in its temporary admin directory.

To copy an existing office, use a trusted H SPACE backup ZIP. Mount it read-only and run the container with command `restore /transfer/office.zip` against a fresh Neon database and empty private R2 bucket. The importer verifies the recorded sizes and hashes, copies original bytes, restores the SQL archive and checks the referenced files. Use only a backup you trust. A failed transfer may leave partial staging data. Keep that environment offline and retry with a fresh target. The existing password is carried over and sessions are cleared. Validate the restored office before directing users to it.

## Operate and recover

On compact screens, open the menu beside the H SPACE logo to find **Backup**. For a layout-only release, update the Cloud Run service image and retain the existing database, bucket and secret references. No migration or restore is required.

Use **Backup → Download backup** from the upper navigation to save a dated ZIP on the laptop. The backup takes a PostgreSQL snapshot, includes recoverable originals and excludes active sessions. It temporarily defers physical removal of unreferenced files while reading the backup. Run the cloud container with command `cleanup` to retry deferred removals. Use the import steps above to recover into a new hosted target.

Validate sign-in, a vehicle and office document upload, download, preview, driver history, printing, restore and permanent deletion in a staging deployment before moving production data.
