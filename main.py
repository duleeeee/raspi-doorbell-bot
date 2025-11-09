import cv2
import RPi.GPIO as GPIO
import time
import os
from telegram.ext import Updater, CommandHandler
import threading

TOKEN = " " # Telegram Bot Token

# GPIO 핀 번호 (BCM 모드 기준)
BUTTON_PIN = 21     # 택트 스위치 입력
LED_PIN    = 6     # LED 출력

CHAT_ID = #Your Chat ID

def setup_gpio():
    """
    GPIO 초기화 함수.
    - 택트 스위치: 입력, 내부 풀업
    - LED: 출력, 초기 상태 LOW (꺼짐)
    """
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
    GPIO.setup(LED_PIN, GPIO.OUT)
    GPIO.output(LED_PIN, GPIO.LOW)

def button_pressed_callback(channel):
    """
    택트 스위치가 눌렸을 때 호출되는 콜백.
    CHAT_ID가 이미 등록되어 있으면 해당 채팅으로 문자 전송.
    """
    global CHAT_ID
    if CHAT_ID:
        message = "초인종이 눌렸습니다! Type /confirm to see"
        updater.bot.send_message(chat_id=CHAT_ID, text=message)
    else:
        # 봇과 채팅을 하지 않았으면 등록 안내를 로그에 표시
        print("[Warning] CHAT_ID가 설정되지 않았습니다. 먼저 /start를 보내 채팅을 등록해주세요.")

def start_command(update, context):
    """
    /start 명령 처리.
    - 이 명령을 받으면 CHAT_ID를 저장하고, 봇이 활성화되었음을 알림.
    """
    global CHAT_ID
    CHAT_ID = update.effective_chat.id
    context.bot.send_message(chat_id=CHAT_ID,
                             text="✅ 문자를 받을 준비가 되었습니다! "
                                  "이제 택트 스위치를 누르면 알려드립니다.\n"
                                  "사진이 필요하면 /confirm, LED를 켜려면 /intruder, 끄려면 /off 를 입력하세요.")

def confirm_command(update, context):
    """
    /confirm 명령 처리.
    - OpenCV로 카메라에서 사진 촬영 → 저장 → Telegram으로 전송
    """
    global CHAT_ID
    CHAT_ID = update.effective_chat.id

    # OpenCV VideoCapture 객체 생성 (0번 카메라)
    cap = cv2.VideoCapture(0)
    # 카메라가 예열될 시간 제공
    time.sleep(2)

    ret, frame = cap.read()
    cap.release()

    if not ret:
        context.bot.send_message(chat_id=CHAT_ID, text="❌ 카메라에서 이미지를 읽어오지 못했습니다.")
        return

    # 사진 저장 경로 (경로는 사용자가 쓰기 권한이 있는 곳으로 지정)
    photo_path = "/tmp/capture.jpg"
    cv2.imwrite(photo_path, frame)

    # Telegram으로 사진 전송
    try:
        with open(photo_path, 'rb') as photo_file:
            context.bot.send_photo(chat_id=CHAT_ID, photo=photo_file,
                                   caption="📸 현재 카메라 화면입니다. Type /intruder to Warn!")
    except Exception as e:
        context.bot.send_message(chat_id=CHAT_ID, text=f"❌ 사진 전송 중 오류 발생:\n{e}")

def intruder_command(update, context):
    """
    /intruder 명령 처리.
    - LED를 켜고, Telegram으로 알림 전송
    """
    global CHAT_ID
    CHAT_ID = update.effective_chat.id
    GPIO.output(LED_PIN, GPIO.HIGH)
    context.bot.send_message(chat_id=CHAT_ID, text="💡 LED를 켰습니다. (침입자 경고)")

    def turn_off_led():
        GPIO.output(LED_PIN, GPIO.LOW)

    timer = threading.Timer(5.0, turn_off_led)
    timer.start()

def off_command(update, context):
    """
    /off 명령 처리.
    - LED를 끄고, Telegram으로 알림 전송
    """
    global CHAT_ID
    CHAT_ID = update.effective_chat.id
    GPIO.output(LED_PIN, GPIO.LOW)
    context.bot.send_message(chat_id=CHAT_ID, text="💡 LED를 껐습니다.")

def main():
    # 메인 함수: GPIO 초기화 → Bot 핸들러 등록 → 버튼 이벤트 등록 → 봇 start
    global updater
    
    # 1) GPIO 세팅
    setup_gpio()

    # 2) Telegram Updater/Dispatcher 생성
    updater = Updater(token=TOKEN, use_context=True)
    dispatcher = updater.dispatcher

    # 3) 커맨드 핸들러 등록
    dispatcher.add_handler(CommandHandler("start", start_command))
    dispatcher.add_handler(CommandHandler("confirm", confirm_command))
    dispatcher.add_handler(CommandHandler("intruder", intruder_command))
    dispatcher.add_handler(CommandHandler("off", off_command))

    # 4) 버튼 이벤트 감지: FALLING edge (풀업 사용 → 스위치 누르면 LOW)
    GPIO.add_event_detect(BUTTON_PIN, GPIO.FALLING,
                          callback=button_pressed_callback,
                          bouncetime=200)

    # 5) 봇 시작
    updater.start_polling()
    print("[Info] Bot이 실행되었습니다. Ctrl+C로 종료할 수 있습니다.")

    # 6) 무한 대기 (블로킹)
    updater.idle()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[Info] 종료 중... GPIO 클린업 수행합니다.")
        GPIO.cleanup()
    except Exception as e:
        print(f"[Error] 예외 발생: {e}")
        GPIO.cleanup()