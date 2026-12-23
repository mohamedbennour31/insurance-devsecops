terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  type    = string
  default = "eu-west-1"
}

variable "quote_bucket_name" {
  type        = string
  description = "Existing S3 bucket for insurance quote artifacts"
}

variable "github_repo" {
  type        = string
  description = "owner/repo for GitHub Actions OIDC deploy role"
  default     = "mohamedbennour31/insurance-devsecops"
}

data "aws_caller_identity" "current" {}

# Example: GitHub Actions OIDC role (no long-lived IAM user keys)
data "aws_iam_policy_document" "github_oidc_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.current.account_id}:oidc-provider/token.actions.githubusercontent.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringLike"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${var.github_repo}:ref:refs/heads/main"]
    }
  }
}

resource "aws_iam_role" "quote_api_deployer" {
  name               = "tendanz-quote-api-deployer"
  assume_role_policy = data.aws_iam_policy_document.github_oidc_assume.json

  tags = {
    Project    = "tendanz-insurance"
    Compliance = "ISO27001-DORA"
  }
}

# Scoped permissions: write quote artifacts only to a specific prefix + log group
data "aws_iam_policy_document" "quote_api_least_privilege" {
  statement {
    sid    = "AllowQuoteArtifactUpload"
    effect = "Allow"
    actions = [
      "s3:PutObject",
      "s3:GetObject"
    ]
    resources = [
      "arn:aws:s3:::${var.quote_bucket_name}/quotes/*"
    ]
  }

  statement {
    sid    = "AllowCloudWatchLogs"
    effect = "Allow"
    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents"
    ]
    resources = [
      "arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:/tendanz/quote-api:*"
    ]
  }
}

resource "aws_iam_role_policy" "quote_api_least_privilege" {
  name   = "tendanz-quote-api-least-privilege"
  role   = aws_iam_role.quote_api_deployer.id
  policy = data.aws_iam_policy_document.quote_api_least_privilege.json
}