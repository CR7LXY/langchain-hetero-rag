# ============================================================
# test_api.py —— API 测试脚本
# 用法：python test_api.py
# 功能：逐一执行需求文档中定义的 10 个测试用例
# ============================================================

import sys
import io
import json
import time
import requests

# 解决 Windows GBK 编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

API_URL = "http://localhost:8001/api/chat"
RESET_URL = "http://localhost:8001/api/reset"

PASS = "✅"
FAIL = "❌"

def test(query: str, session_id: str, expected_route_hint: str = "") -> dict:
    """发送一次问答请求并返回结果"""
    resp = requests.post(
        API_URL,
        json={"query": query, "session_id": session_id},
        timeout=120,
    )
    return resp.json()

def run_tests():
    results = []
    total = 0
    passed = 0

    # ==================== 1. 纯文档测试用例 ====================
    print("=" * 60)
    print("一、纯文档测试用例")
    print("=" * 60)

    # 测试 1
    total += 1
    print(f"\n[测试 {total}] B-200工业水泵 E01 故障怎么维修？")
    r = test("B-200工业水泵 E01 故障怎么维修？", "doc-test-01")
    print(f"  回答：{r['answer'][:120]}...")
    print(f"  来源：{r['source']}")
    print(f"  耗时：{r['cost_time']}s")
    ok = "B-200" in r['source'] or "故障" in r['answer']
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}")
    if ok: passed += 1
    results.append(ok)

    # 测试 2
    total += 1
    print(f"\n[测试 {total}] A-100空压机 E03 故障原因是什么？")
    r = test("A-100空压机 E03 故障原因是什么？", "doc-test-02")
    print(f"  回答：{r['answer'][:120]}...")
    print(f"  来源：{r['source']}")
    print(f"  耗时：{r['cost_time']}s")
    ok = "A-100" in r['source'] or "压力传感器" in r['answer'] or "气压" in r['answer']
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}")
    if ok: passed += 1
    results.append(ok)

    # ==================== 2. 纯数据测试用例 ====================
    print("\n" + "=" * 60)
    print("二、纯数据测试用例")
    print("=" * 60)

    # 测试 3
    total += 1
    print(f"\n[测试 {total}] 客户编号 C1008 购买了多少台设备？")
    r = test("客户编号 C1008 购买了多少台设备？", "sql-test-01")
    print(f"  回答：{r['answer'][:120]}...")
    print(f"  来源：{r['source']}")
    print(f"  耗时：{r['cost_time']}s")
    ok = "2" in r['answer'] or "二" in r['answer'] or "两" in r['answer']
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}（预期：2台）")
    if ok: passed += 1
    results.append(ok)

    # 测试 4
    total += 1
    print(f"\n[测试 {total}] 备件 P001 库存有多少？")
    r = test("备件 P001 库存有多少？", "sql-test-02")
    print(f"  回答：{r['answer'][:120]}...")
    print(f"  来源：{r['source']}")
    print(f"  耗时：{r['cost_time']}s")
    ok = "25" in r['answer']
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}（预期：25）")
    if ok: passed += 1
    results.append(ok)

    # 测试 5
    total += 1
    print(f"\n[测试 {total}] 客户C1008有几条售后工单？")
    r = test("客户C1008有几条售后工单？", "sql-test-03")
    print(f"  回答：{r['answer'][:120]}...")
    print(f"  来源：{r['source']}")
    print(f"  耗时：{r['cost_time']}s")
    ok = "2" in r['answer'] or "二" in r['answer'] or "两" in r['answer']
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}（预期：2条）")
    if ok: passed += 1
    results.append(ok)

    # ==================== 3. 异构混合测试用例（核心验收） ====================
    print("\n" + "=" * 60)
    print("三、异构混合测试用例")
    print("=" * 60)

    # 测试 6
    total += 1
    print(f"\n[测试 {total}] 客户C1008的所有工单对应的故障代码和维修方案分别是什么？")
    r = test("客户C1008的所有工单对应的故障代码和维修方案分别是什么？", "mix-test-01")
    print(f"  回答：{r['answer'][:200]}...")
    print(f"  来源：{r['source']}")
    print(f"  耗时：{r['cost_time']}s")
    ok = ("E01" in r['answer'] or "E02" in r['answer']) and ("数据来源" in r['source'] or "文档来源" in r['source'] or "service_workorder" in r['source'].lower() or "B-200" in r['source'])
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}（预期：E01/E02 + 维修方案 + 双向溯源）")
    if ok: passed += 1
    results.append(ok)

    # 测试 7
    total += 1
    print(f"\n[测试 {total}] 工单WO20260301是什么故障？需要更换哪个备件，库存数量是多少？")
    r = test("工单WO20260301是什么故障？需要更换哪个备件，库存数量是多少？", "mix-test-02")
    print(f"  回答：{r['answer'][:200]}...")
    print(f"  来源：{r['source']}")
    print(f"  耗时：{r['cost_time']}s")
    ok = ("P001" in r['answer'] or "启动继电器" in r['answer']) and ("25" in r['answer'] or "库存" in r['answer'])
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}（预期：E01故障→P001启动继电器→库存25）")
    if ok: passed += 1
    results.append(ok)

    # ==================== 4. 多轮对话测试用例 ====================
    print("\n" + "=" * 60)
    print("四、多轮对话测试用例")
    print("=" * 60)

    session_multi = "multi-turn-test"

    # 第1轮
    total += 1
    print(f"\n[测试 {total}-第1轮] 客户C1008有哪些报修记录？")
    r = test("客户C1008有哪些报修记录？", session_multi)
    print(f"  回答：{r['answer'][:150]}...")
    print(f"  耗时：{r['cost_time']}s")
    ok = "WO2026" in r['answer'] or "2" in r['answer'] or "E01" in r['answer']
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}")
    if ok: passed += 1
    results.append(ok)

    # 第2轮（依赖上轮上下文）
    total += 1
    print(f"\n[测试 {total}-第2轮] 里面E01故障需要更换什么备件，库存多少？")
    r = test("里面E01故障需要更换什么备件，库存多少？", session_multi)
    print(f"  回答：{r['answer'][:150]}...")
    print(f"  来源：{r['source']}")
    print(f"  耗时：{r['cost_time']}s")
    ok = "P001" in r['answer'] or "启动继电器" in r['answer']
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}（预期：P001启动继电器 + 库存信息）")
    if ok: passed += 1
    results.append(ok)

    # ==================== 5. 异常测试 ====================
    print("\n" + "=" * 60)
    print("五、异常测试用例")
    print("=" * 60)

    # 测试 10
    total += 1
    print(f"\n[测试 {total}] 今天天气怎么样？（无关问题）")
    r = test("今天天气怎么样？", "error-test")
    print(f"  回答：{r['answer'][:120]}...")
    print(f"  耗时：{r['cost_time']}s")
    ok = "暂无相关" in r['answer'] or "更换" in r['answer']
    print(f"  {PASS if ok else FAIL} {'通过' if ok else '未通过'}（预期：暂无相关信息，请更换问题重试）")
    if ok: passed += 1
    results.append(ok)

    # ==================== 结果汇总 ====================
    print("\n" + "=" * 60)
    print(f"测试完成：{passed}/{total} 通过")
    print("=" * 60)

    for i, (r, ok) in enumerate(zip(results, [True]*len(results))):
        pass  # results already printed above

    return passed == total


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
