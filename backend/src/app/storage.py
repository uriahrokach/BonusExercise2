import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import Settings

UPLOAD_LIFETIME_SECONDS = 3600
# A neutral type, so a browser never runs an uploaded file as a web page.
CONTENT_TYPE = "application/octet-stream"


class Storage:
    """Uploaded files. Every method except the URL builder blocks on the network."""

    def __init__(self, settings: Settings) -> None:
        self.bucket = settings.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )

    def build_upload_url(self, key: str, size_bytes: int) -> str:
        """A temporary link for uploading one file of exactly this size."""
        return self.client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self.bucket,
                "Key": key,
                "ContentLength": size_bytes,
                "ContentType": CONTENT_TYPE,
            },
            ExpiresIn=UPLOAD_LIFETIME_SECONDS,
        )

    def create_bucket_if_missing(self) -> None:
        try:
            self.client.create_bucket(Bucket=self.bucket)
        except self.client.exceptions.BucketAlreadyOwnedByYou:
            pass

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
        except ClientError as error:
            if error.response["Error"]["Code"] == "404":
                return False
            raise
        return True

    def read(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)
