import os

from .infrai_storage import InfraiStorage


def main() -> None:
    bucket = os.environ.get("ARCHIVE_BUCKET", "commerce-nightly-archive")
    InfraiStorage.from_env().create_bucket(bucket)
    print(f"Archive bucket ready: {bucket}")


if __name__ == "__main__":
    main()

