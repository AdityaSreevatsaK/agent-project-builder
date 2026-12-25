# Provider configuration contract

Agent Project Builder (AET) exposes the supported, non-credential provider fields via agentkit list --json (provider_fields per template). Supply example configuration when generating a project:

~~~bash
agentkit build cloud-demo --provider openai --provider-setting AET_OPENAI_MODEL=example-model
~~~

This previews the settings without writing files. Add --execute to generate. The existing agentkit new command also supports repeatable --provider-setting KEY=VALUE arguments. AET changes only the staged .env.example before atomic publication; no .env is created. Default generation without settings is unchanged.

| Provider | Example fields |
| --- | --- |
| OpenAI | AET_OPENAI_MODEL |
| Anthropic | AET_ANTHROPIC_MODEL |
| Bedrock | AET_BEDROCK_MODEL_ID, AET_AWS_REGION |
| Azure OpenAI | AET_AZURE_OPENAI_DEPLOYMENT, AET_AZURE_OPENAI_ENDPOINT, AET_AZURE_OPENAI_API_VERSION |
| Azure OpenAI with LlamaIndex | Above fields plus AET_AZURE_OPENAI_MODEL |

Fields are optional during source generation. A required_for_live_use marker describes the runtime configuration expected by the integration; it does not certify that the chosen model or endpoint exists. SDK defaults and environment overrides still apply. Supply real credentials outside AET using the provider's secure environment or identity chain.

Only provider-specific identifiers and bare HTTPS Azure origins are accepted. Do not paste secrets into model identifiers or any other setting: the reviewed plan and example configuration are not secret stores. Secret-looking strings cannot be reliably identified by syntax alone. Studio provisioning and managed sessions remain mock-only. No live calls, dependency installations for cloud settings or connectivity checks are performed. Studio renders these fields from the same capability inventory, clears incompatible values on provider/template changes, and includes them in version-1 configuration import/export and plan review. Blank fields retain template defaults.
