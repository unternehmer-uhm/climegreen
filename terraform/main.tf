# ClimeGreen on always-free AWS: Lambda + DynamoDB + CloudFront.
# Nothing outside this terraform/ directory is modified by the deployment.

locals {
  table_name    = "${var.project_name}-mediciones"
  function_name = "${var.project_name}-web"
}

# ---------------------------------------------------------------- DynamoDB
# Provisioned capacity stays well inside the always-free allowance
# (25 GB, 25 RCU, 25 WCU across the account).
resource "aws_dynamodb_table" "mediciones" {
  name           = local.table_name
  billing_mode   = "PROVISIONED"
  read_capacity  = 5
  write_capacity = 5
  hash_key       = "zone"
  range_key      = "date"

  attribute {
    name = "zone"
    type = "S"
  }

  attribute {
    name = "date"
    type = "S"
  }

  lifecycle {
    prevent_destroy = true
  }
}

# ------------------------------------------------------------------- Lambda
resource "null_resource" "lambda_package" {
  triggers = {
    handler      = filesha256("${path.module}/lambda/handler.py")
    requirements = filesha256("${path.module}/lambda/requirements.txt")
    build_script = filesha256("${path.module}/build_package.py")
    web          = filesha256("${path.module}/../src/climegreen/web.py")
    seed         = filesha256("${path.module}/../data/raw/datos_meteorologicos_prueba.csv")
  }

  provisioner "local-exec" {
    command = "${var.python_command} ${path.module}/build_package.py"
  }
}

data "archive_file" "lambda" {
  type        = "zip"
  source_dir  = "${path.module}/build/package"
  output_path = "${path.module}/build/lambda.zip"

  depends_on = [null_resource.lambda_package]
}

resource "aws_iam_role" "lambda" {
  name = "${local.function_name}-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "lambda" {
  name = "${local.function_name}-policy"
  role = aws_iam_role.lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:Scan",
          "dynamodb:BatchWriteItem",
        ]
        Resource = aws_dynamodb_table.mediciones.arn
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogStream",
          "logs:PutLogEvents",
        ]
        Resource = "${aws_cloudwatch_log_group.lambda.arn}:*"
      },
    ]
  })
}

resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${local.function_name}"
  retention_in_days = 14
}

resource "aws_lambda_function" "web" {
  function_name    = local.function_name
  role             = aws_iam_role.lambda.arn
  handler          = "handler.handler"
  runtime          = "python3.13"
  architectures    = ["arm64"]
  memory_size      = 512
  timeout          = 30
  filename         = data.archive_file.lambda.output_path
  source_code_hash = data.archive_file.lambda.output_base64sha256

  environment {
    variables = {
      CLIMEGREEN_TABLE_NAME    = aws_dynamodb_table.mediciones.name
      CLIMEGREEN_ORIGIN_SECRET = random_password.origin_secret.result
    }
  }

  depends_on = [aws_cloudwatch_log_group.lambda]
}

# The function URL is public because CloudFront OAC + IAM auth breaks the
# HTML form POST: AWS requires the client to send the body's SHA-256 in the
# x-amz-content-sha256 header, which a normal form cannot do. Instead,
# CloudFront injects a secret header that only it knows and the handler
# rejects any request without it, so the raw Lambda URL is not a back door.
resource "random_password" "origin_secret" {
  length  = 48
  special = false
}

resource "aws_lambda_function_url" "web" {
  function_name      = aws_lambda_function.web.function_name
  authorization_type = "NONE"
}

resource "aws_lambda_permission" "public_function_url" {
  statement_id           = "AllowPublicFunctionUrl"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = aws_lambda_function.web.function_name
  principal              = "*"
  function_url_auth_type = "NONE"
}

# --------------------------------------------------------------- CloudFront

resource "aws_acm_certificate" "web" {
  provider          = aws.us_east_1
  domain_name       = var.domain_name
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_acm_certificate_validation" "web" {
  count                   = var.enable_custom_domain ? 1 : 0
  provider                = aws.us_east_1
  certificate_arn         = aws_acm_certificate.web.arn
  validation_record_fqdns = [for option in aws_acm_certificate.web.domain_validation_options : option.resource_record_name]
}

resource "aws_cloudfront_distribution" "web" {
  enabled         = true
  is_ipv6_enabled = true
  comment         = "ClimeGreen (Lambda + DynamoDB)"
  aliases         = var.enable_custom_domain ? [var.domain_name] : []

  origin {
    domain_name = replace(replace(aws_lambda_function_url.web.function_url, "https://", ""), "/", "")
    origin_id   = "lambda"

    # Overwrites any visitor-supplied value; only CloudFront knows the secret.
    custom_header {
      name  = "X-ClimeGreen-Origin"
      value = random_password.origin_secret.result
    }

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id       = "lambda"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods         = ["GET", "HEAD"]
    compress               = true

    # Managed policies: CachingDisabled + AllViewerExceptHostHeader.
    # The app is dynamic (forms, filters), so nothing is cached.
    cache_policy_id          = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
    origin_request_policy_id = "b689b0a8-53d0-40ab-baf2-68738e2966ac"
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = !var.enable_custom_domain
    acm_certificate_arn            = var.enable_custom_domain ? aws_acm_certificate.web.arn : null
    ssl_support_method             = var.enable_custom_domain ? "sni-only" : null
    minimum_protocol_version       = var.enable_custom_domain ? "TLSv1.2_2021" : null
  }

  depends_on = [aws_acm_certificate_validation.web]
}
