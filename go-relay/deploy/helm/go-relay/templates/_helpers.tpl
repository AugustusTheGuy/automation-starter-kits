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
