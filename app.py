import os
import json
import gspread
from flask import Flask, request
from oauth2client.service_account import ServiceAccountCredentials
from slack_bolt import App
from slack_bolt.adapter.flask import SlackRequestHandler

# ---------------------------------------------------------
# 1. 환경 설정 및 인증 (기초 공사)
# ---------------------------------------------------------

# ★ 핵심: Render가 찾을 수 있도록 앱 이름을 'app'으로 통일했습니다.
app = Flask(__name__)

# 환경변수에서 비밀번호 가져오기
bot_token = os.environ.get("SLACK_BOT_TOKEN")
signing_secret = os.environ.get("SLACK_SIGNING_SECRET")

# 슬랙 앱 초기화 (토큰이 있을 때만 실행)
try:
    if bot_token and signing_secret:
        slack_app = App(token=bot_token, signing_secret=signing_secret)
        handler = SlackRequestHandler(slack_app)
    else:
        # 토큰이 없으면 빈 껍데기만 둠 (서버가 꺼지는 것 방지)
        slack_app = None
        handler = None
except Exception as e:
    slack_app = None
    handler = None

# 구글 시트 인증 함수 (지갑 열기)
def get_google_sheet_data():
    try:
        json_creds = os.environ.get("GOOGLE_CREDENTIALS_JSON")
        if not json_creds: return None
        
        creds_dict = json.loads(json_creds)
        scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
        client = gspread.authorize(creds)
        
        sheet_id = os.environ.get("GOOGLE_SHEET_ID")
        sheet = client.open_by_key(sheet_id).sheet1
        return sheet
    except Exception as e:
        print(f"시트 연결 오류: {e}")
        return None

# ---------------------------------------------------------
# 2. 봇의 행동 로직 (두뇌)
# ---------------------------------------------------------

if slack_app:
    # 누군가 봇에게 메시지를 보내면 실행되는 함수
    @slack_app.event("message")
    def handle_message_events(body, say):
        event = body.get("event", {})
        text = event.get("text", "")
        
        # 봇 혼자 말하고 혼자 대답하는 무한루프 방지
        if "bot_id" in event: return

        # 구글 시트 열기
        sheet = get_google_sheet_data()
        if not sheet:
            say("죄송합니다. 구글 시트와 연결할 수 없습니다. 설정(환경변수)을 확인해주세요.")
            return

        try:
            # 시트의 모든 데이터를 가져옴 (A열, B열...)
            all_records = sheet.get_all_values()
            found = False
            
            # 한 줄씩 검사
            for row in all_records:
                # A열(row[0])에 있는 단어가 질문에 포함되어 있다면?
                if len(row) >= 2 and row[0] in text: 
                    # B열(row[1]) 내용을 답변으로 보냄
                    say(f"찾으시는 '{row[0]}'에 대한 정보입니다:\n👉 {row[1]}")
                    found = True
                    break
            
            # 시트에 없는 질문일 경우 (반응 안 하려면 아래 두 줄 삭제)
            if not found:
                say("죄송합니다. 아직 배우지 못한 내용입니다. 😢")
                
        except Exception as e:
            say(f"오류가 발생했습니다: {e}")

# ---------------------------------------------------------
# 3. 서버 실행 (문지기)
# ---------------------------------------------------------

# 슬랙에서 신호를 보내는 주소 (문지기)
@app.route("/slack/events", methods=["POST"])
def slack_events():
    if handler:
        return handler.handle(request)
    else:
        return "오류: 슬랙 토큰이 설정되지 않았습니다.", 500

# 서버가 살아있는지 확인하는 주소 (건강검진)
@app.route("/")
def health_check():
    return "서버가 정상적으로 작동 중입니다! (Slack Bot + Google Sheets)"

# 실제 서버 구동
if __name__ == "__main__":
    app.run(port=3000)
