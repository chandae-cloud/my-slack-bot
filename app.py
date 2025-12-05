import os
import json
import gspread
from flask import Flask, request
from oauth2client.service_account import ServiceAccountCredentials
from slack_bolt import App
from slack_bolt.adapter.flask import SlackRequestHandler

# ---------------------------------------------------------
# 1. 환경 설정 및 인증 (Render 환경 변수에서 가져옴)
# ---------------------------------------------------------

# Flask 앱 생성
flask_app = Flask(__name__)

# 슬랙 앱 초기화
slack_app = App(
    token=os.environ.get("SLACK_BOT_TOKEN"),
    signing_secret=os.environ.get("SLACK_SIGNING_SECRET")
)
handler = SlackRequestHandler(slack_app)

# 구글 시트 인증 함수
def get_google_sheet_data():
    try:
        # Render 환경변수에 저장된 JSON 문자열을 파싱
        json_creds = os.environ.get("GOOGLE_CREDENTIALS_JSON")
        if not json_creds:
            print("Error: 구글 인증 정보가 없습니다.")
            return None
            
        creds_dict = json.loads(json_creds)
        
        # 구글 인증 스코프 설정
        scope = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive"
        ]
        
        creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
        client = gspread.authorize(creds)
        
        # 시트 열기
        sheet_id = os.environ.get("12NuM9P-3FNtzXRsBVYSFvI_YhHQDDGeQ4tJJPZWEZnM")
        sheet = client.open_by_key(sheet_id).sheet1  # 첫 번째 시트를 가져옴
        return sheet
    except Exception as e:
        print(f"구글 시트 연결 오류: {e}")
        return None

# ---------------------------------------------------------
# 2. 슬랙 봇 로직 (이곳을 수정하여 답변 방식을 변경하세요)
# ---------------------------------------------------------

# 사용자가 봇을 멘션하거나 메시지를 보냈을 때 실행
@slack_app.event("message")
def handle_message_events(body, say):
    event = body.get("event", {})
    text = event.get("text", "")
    
    # 봇이 쓴 메시지는 무시 (무한 루프 방지)
    if "bot_id" in event:
        return

    # 구글 시트 데이터 가져오기
    sheet = get_google_sheet_data()
    if not sheet:
        say("죄송합니다. 데이터베이스(구글시트) 연결에 실패했습니다.")
        return

    # --- [예시 로직] ---
    # 사용자가 입력한 단어가 A열(1번째 열)에 있는지 찾고, 
    # 있으면 B열(2번째 열)의 값을 답변으로 줌.
    try:
        # 시트의 모든 데이터를 가져옴 (리스트 형태)
        # 예: [['질문', '답변'], ['가격', '500원'], ['위치', '서울']]
        all_records = sheet.get_all_values()
        
        found = False
        for row in all_records:
            # row[0]은 A열, row[1]은 B열
            if len(row) >= 2 and row[0] in text: 
                say(f"찾으시는 '{row[0]}'에 대한 정보입니다:\n👉 {row[1]}")
                found = True
                break
        
        if not found:
            say("죄송합니다. 해당 키워드에 대한 정보가 시트에 없습니다. 😢")
            
    except Exception as e:
        say(f"데이터 처리 중 오류가 발생했습니다: {e}")

# ---------------------------------------------------------
# 3. Flask 웹 서버 엔드포인트 (Render 연결용)
# ---------------------------------------------------------

@flask_app.route("/slack/events", methods=["POST"])
def slack_events():
    return handler.handle(request)

@flask_app.route("/")
def health_check():
    return "서버가 정상적으로 작동 중입니다! (Slack Bot + Google Sheets)"

if __name__ == "__main__":
    flask_app.run(port=3000)