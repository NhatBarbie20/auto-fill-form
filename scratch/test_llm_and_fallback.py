import asyncio
from src.services.pain_record_llm import PainRecordLLMService

sample_clinical_text = """
[turn_1] Speaker 1: Bác sĩ chào anh, anh tên là gì và bao nhiêu tuổi?
[turn_2] Speaker 2: Tôi tên là Nguyễn Văn An, 52 tuổi bác sĩ ạ.
[turn_3] Speaker 1: Anh bị đau ở vị trí nào và đau như thế nào?
[turn_4] Speaker 2: Tôi đau thắt lưng lan xuống chân phải, buốt nhói như điện giật hơn 2 tháng nay.
[turn_5] Speaker 1: Điểm đau hiện tại là mấy điểm trên thang 10?
[turn_6] Speaker 2: Hiện tại khoảng 7 điểm, lúc đau nhất là 8 điểm.
[turn_7] Speaker 1: Anh có dị ứng thuốc gì không?
[turn_8] Speaker 2: Tôi dị ứng với Paracetamol và Penicillin.
"""

async def main():
    llm = PainRecordLLMService()

    print("\n" + "="*70)
    print("TEST 1: ONLINE PROVIDER (Auto Priority)")
    print("="*70)
    res1 = await llm.extract_and_chat(sample_clinical_text, reason="Live Mic (5_turns_batch)")
    print(f"-> Test 1 Result: {len(res1.get('updates', []))} fields extracted.\n")

    print("="*70)
    print("TEST 2: SIMULATED API FAILURE -> AUTOMATIC OFFLINE FALLBACK")
    print("="*70)
    res2 = await llm.extract_and_chat(
        sample_clinical_text,
        custom_provider="google",
        custom_key="invalid_key_1234567890123",
        reason="Live Mic (20s_timeout_batch)"
    )
    print(f"-> Test 2 Fallback Result: {len(res2.get('updates', []))} fields extracted by Fallback NLP.\n")

if __name__ == "__main__":
    asyncio.run(main())
