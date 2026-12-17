# Copilot Studio Client Console Sample

The Copilot Studio Client nows supports both Microsoft Copilot harness for delegated and application permissions. This update should be available worldwide by the end of October 2026

The standard harness currently supports delegated permissions only

## Instructions - Setup

### Prerequisite

To setup for this sample, you will need the following:

1. An Agent Created in Microsoft Copilot Studio
1. Ability to Create a Application Identity in Azure for a Public Client/Native App Registration Or access to an existing Public Client/Native App registration with the CopilotStudio.Copilot.Invoke API Permission assigned. 

### Create a Agent in Copilot Studio

1. Create a Agent in [Copilot Studio](https://copilotstudio.microsoft.com)
   1. Publish your newly created Copilot
   1. Go to **Settings** => **Advanced** => **Metadata** and note the following values:
      1. Schema name
      1. Environment Id
   1. Set the Copilot Studio Agent information in appsettings

      ```json
        "CopilotStudioAgent": {
          "EnvironmentId": "", // Environment ID of environment with the CopilotStudio App.
          "SchemaName": "", // Schema Name of the Copilot to use
          "TenantId": "", // Tenant ID of the App Registration used to login,  this should be in the same tenant as the Copilot.
          "AppClientId": "" // App ID of the App Registration used to login,  this should be in the same tenant as the Copilot.
        }
      ```

## Create an Application Registration in Entra ID - User Interactive Login

This step will require permissions to Create application identities in your Azure tenant. For this sample, you will be creating a Native Client Application Identity, which does not have secrets.

1. Open https://portal.azure.com 
1. Navigate to Entra Id
1. Create an new App Registration in Entra ID 
    1. Provide a Name
    1. Choose "Accounts in this organization directory only"
    1. In the "Select a Platform" list, Choose "Public Client/native (mobile & desktop) 
    1. In the Redirect URI url box, type in `http://localhost` (**note: use HTTP, not HTTPS**)
    1. Then click register.
1. In your newly created application
    1. On the Overview page, Note down for use later when configuring the example application:
        1. the Application (client) ID
        1. the Directory (tenant) ID
    1. Goto Manage
    1. Goto API Permissions
    1. Click Add Permission
        1. In the side panel that appears, Click the tab `API's my organization uses`
        1. Search for `Power Platform API`.
            1. *If you do not see `Power Platform API` see the note at the bottom of this section.*
        1. In the permissions list choose `Delegated Permissions`, `CopilotStudio` and Check `CopilotStudio.Copilots.Invoke`
        1. Click `Add Permissions`
    1. (Optional) Click `Grant Admin consent for copilotsdk`
    1. Close Azure Portal

> **TIP:** If you do not see `Power Platform API` in the list of API's your organization uses, you need to add the Power Platform API to your tenant. To do that, goto [Power Platform API Authentication](https://learn.microsoft.com/power-platform/admin/programmability-authentication-v2#step-2-configure-api-permissions) and follow the instructions on Step 2 to add the Power Platform Admin API to your Tenant

### Instructions - Configure the Example Application - User Interactive Login

With the above information, you can now run the client `CopilostStudioClientSample`.

## Authentication

The CopilotStudio Client requires a Token provided by the developer to operate. For this sample, by default, we are using a user interactive flow to get the user token for the application ID created above. 

The Copilot client will use a named `HttpClient` retrieved from the `IHttpClientFactory` as `mcs` injected in DI. This client needs to be configured with a `DelegatingHandler` to apply a valid Entra ID Token. In this sample using MSAL.

## Securing your agent

This console client does not expose an inbound HTTP agent endpoint, so it has no
JWT token-validation middleware or anonymous launch profile. It obtains Entra
tokens for outbound Copilot Studio requests as described above. Keep credentials
out of source control. The `OutboundHostValidator` settings do not automatically
protect arbitrary `HttpClient` calls; validate destinations in custom client code.

Outbound host validation is opt-in in this sample (`OutboundHostValidator:Enabled` is
`false`). Before deployment, set `Enabled` to `true`, review
`IncludeDefaultMicrosoftHosts` and the `Hosts` allowlist, and keep
`AllowPrivateNetworkAddresses` set to `false`.

See [Prepare an agent for production](https://learn.microsoft.com/en-us/microsoft-365/agents-sdk/production-ready-agent/production-ready-agent?pivots=dotnet).
