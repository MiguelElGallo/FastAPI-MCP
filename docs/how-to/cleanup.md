# Check costs and clean up

The template creates a dedicated resource group with a Linux App Service plan and a web app. Microsoft Entra stores three registrations and their enterprise applications separately in the directory. Removing the resource group alone leaves those registrations behind.

## Before you deploy

Set `SUB` to the intended subscription ID. Check whether Sweden Central lists F1 for Linux and whether the subscription enables a separate security plan.

```bash
SUB='<subscription-id>'
az appservice list-locations --subscription "$SUB" --sku F1 \
  --linux-workers-enabled --query "[?name=='Sweden Central'].name" -o tsv
az security pricing show --subscription "$SUB" --name AppServices \
  --query pricingTier -o tsv
```

Location support does not guarantee available quota. If the second command returns `Standard` or you cannot verify it, check with your subscription owner before deploying. [Defender for App Service](https://learn.microsoft.com/en-us/azure/defender-for-cloud/defender-for-app-service-introduction) can incur costs across plan tiers. Also check for policies that automatically configure diagnostics or paid services. Leave existing protections in place.

## Check the deployed resources

First confirm the selected environment and subscription. Stop if they belong to another project.

```bash
azd env list
azd env get-value AZURE_SUBSCRIPTION_ID
GROUP="$(azd env get-value AZURE_RESOURCE_GROUP)"
az resource list --subscription "$SUB" --resource-group "$GROUP" \
  --query "[].{name:name,type:type}" -o table
az appservice plan list --subscription "$SUB" --resource-group "$GROUP" \
  --query "[].{name:name,sku:sku.name,tier:sku.tier}" -o table
```

Expect a site and a plan with SKU **F1** and tier **Free**. In the Azure portal, open **Cost Management → Cost analysis**, select the correct subscription, filter by the resource group and check actual costs for the deployment period. Billing data can lag. An empty result does not guarantee zero cost.

## Remove this deployment

Only continue if the selected environment owns the entire group and all its resources. Preserve the local `.azure/` folder until you have removed the registrations.

1. Run the [Azure Developer CLI](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/reference) command below. Review the proposed deletions before confirming.

    ```bash
    azd down
    ```

2. Remove the app registrations in the same directory using the local ownership record.

    ```bash
    uv run python scripts/identity.py delete --subscription "$SUB"
    ```

3. Check that the group is gone. Allow time for Azure to finish the deletion.

    ```bash
    az group exists --subscription "$SUB" --name "$GROUP"
    ```

    Expect `false`. In **Microsoft Entra ID → App registrations → All applications**, verify that the three active registrations for this deployment are gone. Check **Enterprise applications** as well.

If setup stopped before provisioning, inspect the subscription for partial resources and run the identity cleanup for any recorded registrations. If the record is missing, verify ownership in the directory before any manual cleanup. A matching display name alone is insufficient.
