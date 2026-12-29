#ifndef _HAS2_MINE_RESPONSE_
#define _HAS2_MINE_RESPONSE_

#include <ArduinoJson.h>

/**
 * @brief ReceiveMine 응답을 검사한 뒤에만 mine에 반영한다.
 *
 * deserializeJson은 파싱 전에 대상 문서를 비운다. mine에 바로 파싱하면 응답이 비었거나
 * 깨졌을 때 role까지 사라져, 다음 갱신이 올 때까지 태그가 동작하지 않는다.
 *
 * @return nullptr이면 반영 성공, 아니면 버린 이유 (mine은 그대로 유지)
 */
template <typename TString>
const char *ApplyMineResponse(JsonDocument &mine, const TString &json)
{
  JsonDocument parsed;
  DeserializationError error = deserializeJson(parsed, json);
  if (error)
  {
    return error.c_str();
  }

  // 서버 연결 실패({"error":...})나 미등록 장치({}) 응답은 정상 JSON이지만 내 정보가 아니다.
  const char *device_name = parsed["device_name"];
  if (device_name == nullptr || device_name[0] == '\0')
  {
    return "no device_name";
  }

  mine = parsed;
  return nullptr;
}

#endif
