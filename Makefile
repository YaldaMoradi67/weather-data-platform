.PHONY: help fmt validate test lint check plan-dev apply-dev destroy-dev invoke-dev

ENV ?= dev
STATE_BUCKET ?= $(shell cd bootstrap && terraform output -raw state_bucket_name 2>/dev/null)

help: ## Show available targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

fmt: ## Format Terraform and Python
	terraform fmt -recursive
	ruff format .

validate: ## terraform validate all roots
	@for d in bootstrap envs/dev envs/prod onprem; do \
		terraform -chdir=$$d init -backend=false -input=false >/dev/null && terraform -chdir=$$d validate || exit 1; \
	done

test: ## Python unit tests + Terraform tests with mocked AWS
	pytest -q
	@for d in modules/secure-bucket envs/dev; do \
		terraform -chdir=$$d init -backend=false -input=false >/dev/null && terraform -chdir=$$d test || exit 1; \
	done

lint: ## tflint, checkov, ruff
	tflint --init && tflint --recursive --config "$(CURDIR)/.tflint.hcl"
	checkov -d . --config-file .checkov.yaml --quiet --compact
	ruff check .

check: validate test lint ## Everything CI runs, locally

plan-dev: ## Plan dev with your local AWS credentials
	terraform -chdir=envs/$(ENV) init -input=false -backend-config="bucket=$(STATE_BUCKET)"
	terraform -chdir=envs/$(ENV) plan

apply-dev: ## Apply dev with your local AWS credentials
	terraform -chdir=envs/$(ENV) apply

invoke-dev: ## Run the ingestion Lambda once and print the result
	aws lambda invoke --function-name weather-$(ENV)-ingest /dev/stdout

destroy-dev: ## Tear down dev (data bucket is force-destroyed in dev)
	terraform -chdir=envs/$(ENV) destroy
