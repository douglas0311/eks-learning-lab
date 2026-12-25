variable "project_name" {
  description = "Project name used in resource names and tags."
  type        = string
}

variable "environment" {
  description = "Environment name used in resource names and tags."
  type        = string
}

variable "force_destroy" {
  description = "Allow terraform destroy to remove the bucket even when it contains objects and versions. Default false: a destroy of a non-empty bucket fails."
  type        = bool
  default     = false
}
