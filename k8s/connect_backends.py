import subprocess
import json
import base64
from dotenv import dotenv_values

K = ["kubectl", "--context", "kind-fraudguard"]

def apply(obj):
    subprocess.run(
        K + ["apply", "--server-side", "-f", "-"],
        input=json.dumps(obj),
        text=True,
        check=True
    )

apply({
    "apiVersion": "v1",
    "kind": "Namespace",
    "metadata": {"name": "fraudguard"}
})

for name, port in [
    ("mlflow", 5000),
    ("postgres", 5432),
    ("redis", 6379)
]:
    cid = subprocess.check_output(
        ["docker", "compose", "ps", "-q", name],
        text=True
    ).strip()

    ip = subprocess.check_output([
        "docker", "inspect", "-f",
        '{{(index .NetworkSettings.Networks "fraudguard_default").IPAddress}}',
        cid
    ], text=True).strip()

    apply({
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {
            "name": name,
            "namespace": "fraudguard"
        },
        "spec": {
            "ports": [{
                "name": "tcp",
                "port": port,
                "targetPort": port
            }]
        }
    })

    apply({
        "apiVersion": "discovery.k8s.io/v1",
        "kind": "EndpointSlice",
        "metadata": {
            "name": name + "-external",
            "namespace": "fraudguard",
            "labels": {
                "kubernetes.io/service-name": name,
                "endpointslice.kubernetes.io/managed-by": "fraudguard"
            }
        },
        "addressType": "IPv4",
        "ports": [{
            "name": "tcp",
            "protocol": "TCP",
            "port": port
        }],
        "endpoints": [{
            "addresses": [ip],
            "conditions": {"ready": True}
        }]
    })

    print(name, ip, "OK")

env = dotenv_values(".env")
keys = ["API_KEY", "POSTGRES_PASSWORD"]

for key in keys:
    if not env.get(key):
        raise RuntimeError("Missing secret: " + key)

apply({
    "apiVersion": "v1",
    "kind": "Secret",
    "metadata": {
        "name": "fraudguard-secrets",
        "namespace": "fraudguard"
    },
    "type": "Opaque",
    "data": {
        key: base64.b64encode(env[key].encode()).decode()
        for key in keys
    }
})

print("Kubernetes backend configuration: OK")
