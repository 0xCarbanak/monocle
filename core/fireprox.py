import atexit
import json
import time
import datetime

import boto3
from botocore.exceptions import ClientError, NoCredentialsError


TARGETS = {
    "login": "https://login.microsoftonline.com",
    "outlook": "https://outlook.office365.com",
    "autodiscover": "https://autodiscover-s.outlook.com",
    "teams": "https://teams.microsoft.com",
}


def _retry(fn, max_retries=4, base_wait=5):
    for attempt in range(max_retries):
        try:
            return fn()
        except ClientError as e:
            if "TooManyRequests" in str(e) and attempt < max_retries - 1:
                wait = base_wait * (2 ** attempt)
                time.sleep(wait)
            else:
                raise


class FireProx:

    def __init__(self, region: str = "us-east-1", profile: str = None):
        self.region = region
        session_kwargs = {"region_name": region}
        if profile:
            session_kwargs["profile_name"] = profile
        self._session = boto3.Session(**session_kwargs)
        self.client = self._session.client("apigateway")
        self.apis: dict[str, str] = {}
        self.url_map: dict[str, str] = {}
        atexit.register(self.cleanup)

    def create_api(self, name: str, target_url: str) -> str:
        template = self._build_template(target_url)

        resp = _retry(lambda: self.client.import_rest_api(
            failOnWarnings=True,
            parameters={"endpointConfigurationTypes": "REGIONAL"},
            body=json.dumps(template).encode(),
        ))
        api_id = resp["id"]
        self.apis[name] = api_id

        _retry(lambda: self.client.create_deployment(
            restApiId=api_id,
            stageName="fire",
        ))

        proxy_url = f"https://{api_id}.execute-api.{self.region}.amazonaws.com/fire/"
        self.url_map[target_url.rstrip("/")] = proxy_url
        return proxy_url

    def setup(self, include_teams: bool = False, tenant_name: str = None):
        self._cleanup_stale()

        created = []
        for key, target in TARGETS.items():
            if key == "teams" and not include_teams:
                continue
            proxy_url = self.create_api(f"monocle-{key}", target)
            created.append((key, proxy_url))
            time.sleep(1)

        if tenant_name:
            sp_target = f"https://{tenant_name}-my.sharepoint.com"
            proxy_url = self.create_api(f"monocle-sp-{tenant_name}", sp_target)
            created.append(("sharepoint", proxy_url))

        return created

    def rewrite_url(self, original_url: str) -> str:
        for target_base, proxy_base in self.url_map.items():
            if original_url.startswith(target_base):
                path = original_url[len(target_base):]
                return proxy_base + path.lstrip("/")
        return original_url

    def cleanup(self):
        for name, api_id in list(self.apis.items()):
            try:
                _retry(lambda aid=api_id: self.client.delete_rest_api(restApiId=aid))
                time.sleep(1)
            except Exception:
                pass
        self.apis.clear()
        self.url_map.clear()

    def _cleanup_stale(self):
        try:
            resp = self.client.get_rest_apis(limit=100)
            for api in resp.get("items", []):
                if api["name"].startswith("monocle-"):
                    try:
                        _retry(lambda aid=api["id"]: self.client.delete_rest_api(restApiId=aid))
                        time.sleep(1)
                    except Exception:
                        pass
        except Exception:
            pass

    def _build_template(self, target_url: str) -> dict:
        return {
            "swagger": "2.0",
            "info": {
                "title": f"monocle-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                "version": "1.0",
            },
            "basePath": "/",
            "schemes": ["https"],
            "paths": {
                "/": {
                    "x-amazon-apigateway-any-method": {
                        "produces": ["application/json"],
                        "responses": {"200": {"description": "200 response"}},
                        "x-amazon-apigateway-integration": {
                            "type": "http",
                            "uri": target_url + "/",
                            "httpMethod": "ANY",
                            "responses": {"default": {"statusCode": "200"}},
                            "passthroughBehavior": "when_no_match",
                        },
                    },
                },
                "/{proxy+}": {
                    "x-amazon-apigateway-any-method": {
                        "produces": ["application/json"],
                        "parameters": [
                            {
                                "name": "proxy",
                                "in": "path",
                                "required": True,
                                "type": "string",
                            },
                        ],
                        "responses": {"200": {"description": "200 response"}},
                        "x-amazon-apigateway-integration": {
                            "type": "http_proxy",
                            "uri": target_url + "/{proxy}",
                            "httpMethod": "ANY",
                            "responses": {"default": {"statusCode": "200"}},
                            "requestParameters": {
                                "integration.request.path.proxy": "method.request.path.proxy",
                            },
                            "passthroughBehavior": "when_no_match",
                        },
                    },
                },
            },
        }

    @staticmethod
    def check_credentials(region: str = "us-east-1", profile: str = None) -> bool:
        try:
            session_kwargs = {"region_name": region}
            if profile:
                session_kwargs["profile_name"] = profile
            session = boto3.Session(**session_kwargs)
            sts = session.client("sts")
            sts.get_caller_identity()
            return True
        except (NoCredentialsError, ClientError):
            return False
