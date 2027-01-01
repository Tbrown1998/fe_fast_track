variable "instance_type" {
  description = "Instance type of server"
  type        = string
  default     = "t3.micro"
}

variable "my_ip" {
  description = "My home IP, ending in /32"
  type        = string
}

variable "region" {
  description = "AWS region"
  type        = string
  default     = "eu-central-1"
}

variable "vpc_cidr" {
  description = "Address range of the VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "public_subnet_cidr" {
  description = "Address range of the public subnet"
  type        = string
  default     = "10.0.1.0/24"
}

variable "private_subnet_cidr" {
  description = "Address range of the private subnet"
  type        = string
  default     = "10.0.2.0/24"
}