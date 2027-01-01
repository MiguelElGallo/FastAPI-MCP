# Review log

## Before implementation

Two independent reviews covered Entra authorization and Azure hosting after the plan and diagrams were drawn.

* Entra includes [preauthorized permissions](https://learn.microsoft.com/en-us/entra/identity-platform/scopes-oidc#preauthorization) in tokens. Split the client into two registrations for reproducible Reader and Planner runs. Verify both discovery filtering and direct calls. Check the metadata URL, resource and authority before sending credentials.
* Keep the web app on F1 in Sweden Central. Count apps separately from deployment slots. Confirm the resulting inventory and retain only free resources. Include the four documentation paths and the optional GitHub Actions workflow in the walkthrough.
* The diagram geometry check caught a connector too close to a corner. Moved it and reran the checks.

## Implementation and retest

* Verified the unauthenticated challenge, Entra sign-in and the two permission sets against the Linux F1 deployment. Reader got the stock count, a REST 403 for planning and a denial on a direct MCP call. Planner got the same six-unit preview over both interfaces. Both profiles opened the catalog resource and retrieved the prompt.
* Reviewed how the CLI selects an environment and where it sends credentials. Reject conflicting shell and azd settings. Check the metadata location, resource, authority and scopes before opening the browser. Restrict the session response to a short list of verified fields and disable caching.
* Reviewed the registration script for retries and cleanup. Tests exercise interrupted setup, reuse of the recorded IDs and refusal to delete unrelated registrations. Live teardown is deliberately separate from testing.
* Compared the Ruff configuration with Pamela Fox’s [Entra MCP server](https://github.com/pamelafox/entra-cimd-mcp-server/blob/1517403d52ab490e936b46c491ad3bea1093358b/pyproject.toml) and [Python MCP workshop](https://github.com/pamelafox/python-mcp-workshop/blob/88c9e0dedab905c8d0b7b27368ab2e3442903b58/pyproject.toml). Use 120 columns and E, F, I and UP for Python 3.12. Run ty as an additional check. Added type annotations, rationale for the security checks and shared parameter descriptions for OpenAPI and MCP.
* Ran all 53 tests, Ruff formatting, lint and ty again. Redeployed the reviewed service and repeated both interactive sign-ins with the same account. Stock remained at 14 after the preview.
* Built the Zensical site in strict mode and checked the four Diátaxis paths, internal links, mobile layout and diagram sizing. Reviewed the English video, captions and masked portal images before publication.
