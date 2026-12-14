# Jenkins (Phase 5)

You build this: casc.yaml (Jenkins Configuration as Code), the plugin list, and the Jenkinsfile at the repo root.
Pipeline: checkout, test, build images tagged with the Git commit, Trivy scan, push to registry, bump the image tag in deploy/k8s, smoke test after Argo CD syncs.
Tickets: plan doc, Phase 5.
