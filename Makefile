# ==========================================
# VARIABLES
# ==========================================
REGISTRY      := registry.weupbook.com
IMAGE_NAME    := ai-chatbot
FULL_IMAGE_NAME := $(REGISTRY)/$(IMAGE_NAME)

# Kiến trúc đích cho Production VM
PLATFORM      := linux/amd64

# Versioning
GIT_HASH      := $(shell git rev-parse --short HEAD 2>/dev/null)
BUILD_VERSION := $(shell date +%Y%m%d%H%M%S)
IMAGE_TAG     := $(GIT_HASH)-v$(BUILD_VERSION)

# Colors
GREEN  := \033[0;32m
YELLOW := \033[0;33m
RED    := \033[0;31m
NC     := \033[0m

# ==========================================
# CORE TARGETS
# ==========================================

.PHONY: help build build-with-env push build-and-push setup-buildx

help: ## Hiển thị danh sách các lệnh
	@echo "$(GREEN)Các lệnh có sẵn:$(NC)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(YELLOW)%-25s$(NC) %s\n", $$1, $$2}'

check-git:
	@if [ -z "$(GIT_HASH)" ]; then \
		echo "$(RED)Lỗi: Không lấy được Git Hash. Hãy chắc chắn bạn đang trong thư mục git.$(NC)"; \
		exit 1; \
	fi

setup-buildx: ## Khởi tạo builder hỗ trợ đa kiến trúc (Chỉ cần chạy 1 lần)
	@echo "$(YELLOW)Đang kiểm tra và thiết lập Docker Buildx...$(NC)"
	@docker buildx create --name weup-builder --use || true
	@docker buildx inspect --bootstrap

build: check-git setup-buildx ## Build Image cho AMD64 (Sử dụng buildx)
	@echo "$(GREEN)Bắt đầu Build cho kiến trúc $(PLATFORM)...$(NC)"
	@echo "Tag: $(IMAGE_TAG)"
	docker buildx build --platform $(PLATFORM) \
		-t $(FULL_IMAGE_NAME):$(IMAGE_TAG) \
		-t $(FULL_IMAGE_NAME):$(GIT_HASH) \
		-t $(FULL_IMAGE_NAME):latest \
		--load .
	@echo "$(GREEN)Build thành công bản $(PLATFORM)!$(NC)"

build-with-env: check-git setup-buildx ## Build kèm file .env (ENV_FILE_PATH=/path/to/.env)
	@if [ -z "$(ENV_FILE_PATH)" ]; then \
		echo "$(RED)Lỗi: Thiếu tham số ENV_FILE_PATH.$(NC)"; exit 1; \
	fi
	@echo "$(GREEN)Đang copy file cấu hình từ: $(ENV_FILE_PATH)$(NC)"
	@mkdir -p env && cp "$(ENV_FILE_PATH)" env/.env.production
	docker buildx build --platform $(PLATFORM) \
		-t $(FULL_IMAGE_NAME):$(IMAGE_TAG) \
		-t $(FULL_IMAGE_NAME):$(GIT_HASH) \
		-t $(FULL_IMAGE_NAME):latest \
		--load .
	@echo "$(GREEN)Build thành công với ENV!$(NC)"

push: check-git ## Đẩy Image lên Registry
	@echo "$(GREEN)Đang đẩy Image lên $(REGISTRY)...$(NC)"
	docker push $(FULL_IMAGE_NAME):$(IMAGE_TAG)
	docker push $(FULL_IMAGE_NAME):$(GIT_HASH)
	docker push $(FULL_IMAGE_NAME):latest
	@echo "$(GREEN)Push thành công!$(NC)"

build-and-push: build push ## Quy trình trọn gói: Build xong Push luôn

.DEFAULT_GOAL := help
