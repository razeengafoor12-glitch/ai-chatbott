services:
  - type: web
    name: raga-ai-app
    runtime: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: python app.py
    healthCheckPath: /
    envVars:
      - key: AI_PROVIDER
        value: gemini
      - key: GEMINI_MODEL
        value: gemini-2.5-flash
      - key: GEMINI_TIMEOUT_SECONDS
        value: "90"
      - key: APP_NAME
        value: Raga AI App
      - key: ASSISTANT_NAME
        value: Vasu Bot
      - key: MEMORY_ENABLED
        value: "true"
      - key: MEMORY_MESSAGES
        value: "40"
      - key: IMAGE_GENERATION_ENABLED
        value: "false"
      - key: GEMINI_API_KEY
        sync: false
      - key: OWNER_DASHBOARD_KEY
        sync: false
        
