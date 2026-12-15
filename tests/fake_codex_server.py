"""测试专用 stdio 服务，不连接模型，不使用真实登录。"""
import json
import os
import sys
import time

mode = sys.argv[1] if len(sys.argv) > 1 else "normal"
threads = {}
account_reads = 0


def send(value):
    print(json.dumps(value), flush=True)


for line in sys.stdin:
    message = json.loads(line)
    method, params, request_id = message.get("method"), message.get("params", {}), message.get("id")
    if method == "initialized":
        continue
    if method == "initialize":
        send({"id": request_id, "result": {"userAgent": "test"}})
    elif method == "account/read":
        account_reads += 1
        account_type = "apiKey" if mode == "apikey" or (mode == "auth_change" and account_reads > 1) else "chatgpt"
        send({"id": request_id, "result": {"account": {"type": account_type}}})
    elif method == "config/read":
        send({"id": request_id, "result": {"config": {"mcp_servers": {"server.with.dot": {"command": "unused"}}, "chatgpt_base_url": "https://chatgpt.com/backend-api"}}})
    elif method == "thread/start":
        thread_id = f"thread-{len(threads) + 1}"
        threads[thread_id] = params
        effort = "high" if mode == "wrong_effort" else params.get("config", {}).get("model_reasoning_effort", "high")
        send({"id": request_id, "result": {"thread": {"id": thread_id}, "reasoningEffort": effort}})
    elif method == "turn/start":
        if mode == "timeout":
            time.sleep(30)
            continue
        if mode == "crash":
            sys.exit(1)
        thread_id = params["threadId"]
        turn_id = "turn-" + thread_id
        denied = False
        if mode == "tool_request":
            send({"id": "approval-test", "method": "item/commandExecution/requestApproval", "params": {}})
            denied = "error" in json.loads(sys.stdin.readline())
        # 确认 ACK 前到达的通知不会丢失；其他线程的完成事件必须忽略。
        send({"method": "turn/completed", "params": {"threadId": "unrelated", "turn": {"id": turn_id, "status": "completed"}}})
        result = {"answer": params["input"][0]["text"], "thread_id": thread_id, "thread_options": threads[thread_id], "turn_effort": params.get("effort"), "pid": os.getpid(), "request_denied": denied}
        send({"method": "item/completed", "params": {"threadId": thread_id, "turnId": turn_id, "item": {"type": "agentMessage", "id": "answer", "phase": "final_answer", "text": json.dumps(result)}}})
        send({"id": request_id, "result": {"turn": {"id": turn_id, "status": "inProgress"}}})
        turn = {"id": turn_id, "status": "failed", "error": {"message": "usage limit reached: PRIVATE DIAGNOSTICS"}} if mode == "quota" else {"id": turn_id, "status": "completed"}
        send({"method": "turn/completed", "params": {"threadId": thread_id, "turn": turn}})
    elif method == "thread/unsubscribe":
        send({"id": request_id, "result": {"status": "unsubscribed"}})
    else:
        send({"id": request_id, "error": {"code": -32601, "message": "unsupported"}})
