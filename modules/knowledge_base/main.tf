resource "aws_s3_bucket" "knowledge_source" {
  bucket        = "${var.project_name}-${var.environment}-knowledge-source"
  force_destroy = var.force_destroy

  tags = {
    Name        = "${var.project_name}-${var.environment}-knowledge-source"
    Environment = var.environment
  }
}

resource "aws_s3_bucket_versioning" "knowledge_source" {
  bucket = aws_s3_bucket.knowledge_source.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "knowledge_source" {
  bucket = aws_s3_bucket.knowledge_source.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "knowledge_source" {
  bucket = aws_s3_bucket.knowledge_source.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
