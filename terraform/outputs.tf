output "cloudfront_domain" {
  description = "CloudFront domain to test before touching DNS."
  value       = aws_cloudfront_distribution.web.domain_name
}

output "cloudfront_url" {
  description = "Test URL (custom domain once enable_custom_domain is true)."
  value       = var.enable_custom_domain ? "https://${var.domain_name}" : "https://${aws_cloudfront_distribution.web.domain_name}"
}

output "dynamodb_table" {
  description = "DynamoDB table holding the measurements."
  value       = aws_dynamodb_table.mediciones.name
}

output "acm_validation_records" {
  description = "Add this CNAME in Cloudflare, then re-apply with enable_custom_domain=true."
  value = [
    for option in aws_acm_certificate.web.domain_validation_options : {
      name  = option.resource_record_name
      type  = option.resource_record_type
      value = option.resource_record_value
    }
  ]
}

output "dns_next_step" {
  description = "Final DNS change, only after the CloudFront URL works."
  value       = "In Cloudflare, change the climegreen CNAME from appwrite.network to ${aws_cloudfront_distribution.web.domain_name}"
}
