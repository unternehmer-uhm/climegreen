variable "aws_region" {
  description = "Region for Lambda and DynamoDB."
  type        = string
  default     = "eu-west-1"
}

variable "project_name" {
  description = "Name prefix for the created resources."
  type        = string
  default     = "climegreen"
}

variable "domain_name" {
  description = "Public domain served through CloudFront."
  type        = string
  default     = "climegreen.luxsovereign.tech"
}

variable "enable_custom_domain" {
  description = <<-EOT
    Set to true only after adding the ACM DNS validation record shown in the
    outputs to Cloudflare. First apply with false, add the record, then apply
    again with true so CloudFront serves the custom domain.
  EOT
  type        = bool
  default     = false
}

variable "python_command" {
  description = "Python executable used to build the Lambda package."
  type        = string
  default     = "python3"
}
