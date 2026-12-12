"""Manifiesto del conector «Drive Metadatos - MLDATA» (Airbyte declarativo, CDK 4.3.0).

Solo llama a files.list de la API de Drive v3: fichas de archivos y carpetas, nunca contenido.
Los campos salen planos y en español para que dbt los lea sin interpretar JSON.
"""
API = "https://www.googleapis.com/drive/v3"
TOKEN_URL = "https://oauth2.googleapis.com/token"
STREAM = "drive_metadatos"
CAMPOS_API = ("nextPageToken,incompleteSearch,files(id,name,parents,mimeType,size,md5Checksum,createdTime,modifiedTime,"
              "shared,webViewLink,owners(displayName,emailAddress),lastModifyingUser(displayName,emailAddress))")

# campo de salida -> expresión sobre el registro de la API
CAMPOS = {
    "elemento_id": "record['id']",
    "nombre": "record['name']",
    "carpeta_id": "(record.get('parents') or [''])[0]",
    "tipo_mime": "record['mimeType']",
    "tamano_bytes": "record.get('size', '')",
    "huella": "record.get('md5Checksum', '')",
    "creado_en": "record.get('createdTime', '')",
    "modificado_en": "record.get('modifiedTime', '')",
    "compartido": "'si' if record.get('shared') else 'no'",
    "enlace": "record.get('webViewLink', '')",
    "propietario_nombre": "(record.get('owners') or [{}])[0].get('displayName', '')",
    "propietario_email": "(record.get('owners') or [{}])[0].get('emailAddress', '')",
    "modificador_nombre": "(record.get('lastModifyingUser') or {}).get('displayName', '')",
    "modificador_email": "(record.get('lastModifyingUser') or {}).get('emailAddress', '')",
}
ORIGINALES = ["id", "name", "parents", "mimeType", "size", "md5Checksum", "createdTime", "modifiedTime", "shared",
              "webViewLink", "owners", "lastModifyingUser"]


def manifiesto(api=API, token_url=TOKEN_URL):
    secreto = {"type": "string", "airbyte_secret": True}
    return {
        "version": "4.3.0",
        "type": "DeclarativeSource",
        "check": {"type": "CheckStream", "stream_names": [STREAM]},
        "spec": {"type": "Spec", "connection_specification": {
            "type": "object", "$schema": "http://json-schema.org/draft-07/schema#",
            "required": ["client_id", "client_secret", "refresh_token"], "additionalProperties": True,
            "properties": {"client_id": {"type": "string", "title": "OAuth client ID", "order": 0},
                           "client_secret": {**secreto, "title": "OAuth client secret", "order": 1},
                           "refresh_token": {**secreto, "title": "Refresh token", "order": 2}}}},
        "streams": [{
            "type": "DeclarativeStream",
            "name": STREAM,
            "primary_key": ["elemento_id"],
            "retriever": {
                "type": "SimpleRetriever",
                "requester": {
                    "type": "HttpRequester", "url_base": api, "path": "files", "http_method": "GET",
                    "authenticator": {"type": "OAuthAuthenticator", "token_refresh_endpoint": token_url,
                                      "grant_type": "refresh_token", "client_id": "{{ config['client_id'] }}",
                                      "client_secret": "{{ config['client_secret'] }}",
                                      "refresh_token": "{{ config['refresh_token'] }}"},
                    "request_parameters": {"q": "trashed = false", "fields": CAMPOS_API, "spaces": "drive",
                                           "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}},
                "record_selector": {"type": "RecordSelector", "extractor": {"type": "DpathExtractor", "field_path": ["files"]}},
                "paginator": {
                    "type": "DefaultPaginator",
                    "page_size_option": {"type": "RequestOption", "inject_into": "request_parameter", "field_name": "pageSize"},
                    "page_token_option": {"type": "RequestOption", "inject_into": "request_parameter", "field_name": "pageToken"},
                    "pagination_strategy": {"type": "CursorPagination", "page_size": 1000,
                                            "cursor_value": "{{ response.get('nextPageToken', '') }}",
                                            "stop_condition": "{{ not response.get('nextPageToken') }}"}}},
            "transformations": [
                {"type": "AddFields", "fields": [{"type": "AddedFieldDefinition", "path": [k], "value": "{{ " + v + " }}",
                                                  "value_type": "string"} for k, v in CAMPOS.items()]},
                {"type": "RemoveFields", "field_pointers": [[c] for c in ORIGINALES]}],
            "schema_loader": {"type": "InlineSchemaLoader", "schema": {
                "type": "object", "$schema": "http://json-schema.org/draft-07/schema#",
                "properties": {k: {"type": ["null", "string"]} for k in CAMPOS}}},
        }],
    }
