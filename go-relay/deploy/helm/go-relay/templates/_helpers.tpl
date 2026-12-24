{{- define "go-relay.fullname" -}}{{ .Release.Name }}-go-relay{{- end -}}
{{- define "go-relay.labels" -}}
app.kubernetes.io/name: go-relay
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end -}}
{{- define "go-relay.selector" -}}
app.kubernetes.io/name: go-relay
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "go-relay.serviceAccount" -}}{{ .Values.serviceAccount.name | default (include "go-relay.fullname" .) }}{{- end -}}
{{- define "go-relay.databaseEnv" -}}
{{- if .Values.database.existingSecret }}
- name: DATABASE_URL
  valueFrom: { secretKeyRef: { name: {{ .Values.database.existingSecret }}, key: DATABASE_URL } }
{{- else if .Values.database.url }}
- { name: DATABASE_URL, value: {{ .Values.database.url | quote }} }
{{- end }}
{{- with .Values.extraEnv }}
{{ toYaml . }}
{{- end }}
{{- end -}}
