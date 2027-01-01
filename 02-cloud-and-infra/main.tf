data "aws_caller_identity" "current" {}

# ---------- Network ----------

# VPC
resource "aws_vpc" "vpc_network" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "fe-fast-track-vpc"
  }
}

# Public subnet
resource "aws_subnet" "public_subnet" {
  vpc_id                  = aws_vpc.vpc_network.id
  cidr_block              = var.public_subnet_cidr
  availability_zone       = "${var.region}a"
  map_public_ip_on_launch = true

  tags = {
    Name = "fe-fast-track-public-subnet"
  }
}

# Private subnet
resource "aws_subnet" "private_subnet" {
  vpc_id            = aws_vpc.vpc_network.id
  cidr_block        = var.private_subnet_cidr
  availability_zone = "${var.region}b"

  tags = {
    Name = "fe-fast-track-private-subnet"
  }
}

# Internet gateway
resource "aws_internet_gateway" "igw" {
  vpc_id = aws_vpc.vpc_network.id

  tags = {
    Name = "fe-fast-track-igw"
  }
}

# Public route table
resource "aws_route_table" "public_route_table" {
  vpc_id = aws_vpc.vpc_network.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.igw.id
  }

  tags = {
    Name = "fe-fast-track-public-rt"
  }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public_subnet.id
  route_table_id = aws_route_table.public_route_table.id
}

# Private route table (no internet route)
resource "aws_route_table" "private_route_table" {
  vpc_id = aws_vpc.vpc_network.id

  tags = {
    Name = "fe-fast-track-private-rt"
  }
}

resource "aws_route_table_association" "private" {
  subnet_id      = aws_subnet.private_subnet.id
  route_table_id = aws_route_table.private_route_table.id
}

# ---------- Storage ----------

# S3 bucket
resource "aws_s3_bucket" "raw_data" {
  bucket = "fe-fast-track-bucket-${data.aws_caller_identity.current.account_id}"

  tags = {
    Name = "fe-fast-track-bucket"
  }
}

# ---------- Permissions ----------

# 1. Policy: what is allowed
resource "aws_iam_policy" "s3_read_only" {
  name = "fe-fast-track-s3-read-only"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = aws_s3_bucket.raw_data.arn
      },
            {
        Effect   = "Allow"
        Action   = "s3:ListAllMyBuckets"
        Resource = "*"
      }
      #,
      # {
      #   Effect   = "Allow"
      #   Action   = "s3:GetObject"
      #   Resource = "${aws_s3_bucket.raw_data.arn}/*"
      # }
    ]
  })
}

# 2. Role: who may use it
resource "aws_iam_role" "ec2_role" {
  name = "fe-fast-track-ec2-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect    = "Allow"
        Action    = "sts:AssumeRole"
        Principal = { Service = "ec2.amazonaws.com" }
      }
    ]
  })

  tags = {
    Name = "fe-fast-track-ec2-role"
  }
}

# 3. Join the policy to the role
resource "aws_iam_role_policy_attachment" "ec2_s3_read_only" {
  role       = aws_iam_role.ec2_role.name
  policy_arn = aws_iam_policy.s3_read_only.arn
}

# 4. Holder that lets EC2 use the role
resource "aws_iam_instance_profile" "ec2_profile" {
  name = "fe-fast-track-ec2-profile"
  role = aws_iam_role.ec2_role.name
}


# ---------- Firewall ----------

# Security group
resource "aws_security_group" "ec2_sg" {
  name        = "fe-fast-track-ec2-sg"
  description = "Allow SSH from my home IP and all outbound traffic"
  vpc_id      = aws_vpc.vpc_network.id

  tags = {
    Name = "fe-fast-track-ec2-sg"
  }
}

# Inbound: SSH from my house only
resource "aws_vpc_security_group_ingress_rule" "ssh_from_home" {
  security_group_id = aws_security_group.ec2_sg.id
  cidr_ipv4         = var.my_ip
  ip_protocol       = "tcp"
  from_port         = 22
  to_port           = 22
}

# Outbound: everything allowed
resource "aws_vpc_security_group_egress_rule" "all_outbound" {
  security_group_id = aws_security_group.ec2_sg.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}


# # EC2 server
# resource "aws_instance" "ec2_server" {
#   ami                    = "<ami-id>"
#   instance_type          = "t3.micro"
#   subnet_id              = aws_subnet.public_subnet.id
#   vpc_security_group_ids = [aws_security_group.ec2_sg.id]
#   iam_instance_profile   = aws_iam_instance_profile.ec2_profile.name

#   tags = {
#     Name = "fe-fast-track-ec2"
#   }
# }


# ---------- Server ----------

# Look up the newest official Amazon Linux 2023 image
data "aws_ami" "amazon_linux" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }
}

# EC2 server
resource "aws_instance" "ec2_server" {
  ami                    = data.aws_ami.amazon_linux.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.public_subnet.id
  vpc_security_group_ids = [aws_security_group.ec2_sg.id]
  iam_instance_profile   = aws_iam_instance_profile.ec2_profile.name

  tags = {
    Name = "fe-fast-track-ec2"
  }
}