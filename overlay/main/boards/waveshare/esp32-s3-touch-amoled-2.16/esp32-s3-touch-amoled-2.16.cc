#include "wifi_board.h"
#include "display/lcd_display.h"
#include "esp_lcd_co5300.h"

#include "codecs/box_audio_codec.h"
#include "application.h"
#include "button.h"
#include "led/single_led.h"
#include "mcp_server.h"
#include "config.h"
#include "power_save_timer.h"
#include "axp2101.h"
#include "i2c_device.h"

#include <esp_log.h>
#include <esp_timer.h>
#include <mbedtls/base64.h>
#include <esp_lcd_panel_vendor.h>
#include <driver/i2c_master.h>
#include <driver/spi_master.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_io_expander_tca9554.h"
#include "settings.h"
#include "assets/lang_config.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <ctime>
#include <string>
#include <vector>
#include <cstring>
#include <mutex>

#include <esp_lcd_touch_cst9217.h>
#include <esp_lvgl_port.h>
#include <lvgl.h>


// ===================== 啵酱 · 人物化关系数值 =====================
// 五个维度（0-100），惰性衰减：只在开机/被查询时按经过时间一次性结算。
// 存 NVS，掉电不丢；不认识的人从"陌生"开始，靠互动慢慢走近。
class PetStateStore {
public:
    void Load() {
        std::lock_guard<std::mutex> lock(mutex_);
        LoadLocked();
    }

    void LoadLocked() {
        Settings settings("pet", false);
        affinity_ = settings.GetInt("aff", 30);
        mood_ = settings.GetInt("mood", 50);
        energy_ = settings.GetInt("ener", 85);
        trust_ = settings.GetInt("trust", 10);
        patience_ = settings.GetInt("pat", 70);
        last_ts_ = settings.GetInt("last", 0);
        first_ts_ = settings.GetInt("first", 0);
        touches_ = settings.GetInt("tch", 0);
        aff_carry_ = settings.GetInt("affc", 0);
        chats_today_ = settings.GetInt("chat", 0);
        trust_gain_today_ = settings.GetInt("trustd", 0);
        memories_ = settings.GetString("mem", "");
        memories_backup_ = settings.GetString("membak", "");
        nudge_day_ = settings.GetString("nday", "");
        last_nudge_ts_ = settings.GetInt("nts", 0);
        last_nudge_text_ = settings.GetString("ntext", "");
        last_interact_ts_ = settings.GetInt("lasti", 0);
        day_ = settings.GetString("day", "");
        Clamp();
    }

    void Save() {
        std::lock_guard<std::mutex> lock(mutex_);
        SaveLocked();
    }

    void SaveLocked() {
        Settings settings("pet", true);
        settings.SetInt("aff", affinity_);
        settings.SetInt("mood", mood_);
        settings.SetInt("ener", energy_);
        settings.SetInt("trust", trust_);
        settings.SetInt("pat", patience_);
        settings.SetInt("last", (int32_t)last_ts_);
        settings.SetInt("first", (int32_t)first_ts_);
        settings.SetInt("tch", touches_);
        settings.SetInt("affc", aff_carry_);
        settings.SetInt("chat", chats_today_);
        settings.SetInt("trustd", trust_gain_today_);
        settings.SetString("mem", memories_);
        settings.SetString("membak", memories_backup_);
        settings.SetString("nday", nudge_day_);
        settings.SetInt("nts", last_nudge_ts_);
        settings.SetString("ntext", last_nudge_text_);
        settings.SetInt("lasti", last_interact_ts_);
        settings.SetString("day", day_);
    }

    // 按经过时间结算衰减/恢复
    void Tick() {
        std::lock_guard<std::mutex> lock(mutex_);
        TickLocked();
    }

    void TickLocked() {
        time_t now = time(nullptr);
        if (now < 1700000000) {
            return;  // 还没同步到真实时间，先不动数值
        }
        if (last_ts_ == 0) {
            first_ts_ = now;
            last_ts_ = now;
            day_ = Today();
            SaveLocked();
            return;
        }
        int64_t elapsed = (int64_t)now - last_ts_;
        if (elapsed < 60) {
            return;
        }
        double hours = (double)elapsed / 3600.0;
        // 好感：每满 24 小时 -1，保留 20 的底线。
        // 用秒数余量累加，这样无论结算间隔是 1 小时还是 3 天，衰减都是准的。
        aff_carry_ += (int32_t)std::min<int64_t>(elapsed, 86400 * 400);
        while (aff_carry_ >= 86400) {
            affinity_ = std::max(20, affinity_ - 1);
            aff_carry_ -= 86400;
        }
        // 心情：每小时向 50 回归，约 6 小时完成大半
        mood_ += (int)std::lround((50 - mood_) * std::min(1.0, hours / 6.0));
        // 精力：白天每 30 分钟 -1（最低 20），23:00-7:00 按睡眠恢复（每 10 分钟 +1）
        struct tm tm_now;
        time_t now_t = now;
        localtime_r(&now_t, &tm_now);
        if (tm_now.tm_hour >= 23 || tm_now.tm_hour < 7) {
            energy_ = std::min(100, energy_ + (int)(elapsed / 600));
        } else {
            energy_ = std::max(20, energy_ - (int)(elapsed / 1800));
        }
        // 耐心：每小时恢复 1，最高 100（恢复得慢，才值得被消耗）
        patience_ = std::min(100, patience_ + (int)(elapsed / 3600));
        last_ts_ = now;

        std::string today = Today();
        if (today != day_) {  // 跨天，摸头和聊天次数重置
            day_ = today;
            touches_ = 0;
            chats_today_ = 0;
            trust_gain_today_ = 0;
        }
        Clamp();
        SaveLocked();
    }

    // 被摸头：好感+1（每天前 5 次才有效，人会腻），心情+5，耐心+10
    int TouchHead() {
        std::lock_guard<std::mutex> lock(mutex_);
        TickLocked();
        int gain = touches_ < 5 ? 1 : 0;
        affinity_ = std::min(100, affinity_ + gain);
        mood_ = std::min(100, mood_ + 5);
        patience_ = std::min(100, patience_ + 10);
        energy_ = std::max(0, energy_ - 1);
        touches_++;
        last_interact_ts_ = (int32_t)time(nullptr);
        if (touches_ == 1) {
            day_ = Today();
        }
        Clamp();
        SaveLocked();
        return gain;
    }


    // 一轮对话结束：好感 +1（每天最多 3 次），心情 +2，耐心 +5
    void NoteChat() {
        std::lock_guard<std::mutex> lock(mutex_);
        TickLocked();
        if (chats_today_ >= 3) {
            return;
        }
        chats_today_++;
        last_interact_ts_ = (int32_t)time(nullptr);
        affinity_ = std::min(100, affinity_ + 1);
        if (trust_gain_today_ < 6) {
            trust_ = std::min(100, trust_ + 1);
            trust_gain_today_ += 1;
        }
        mood_ = std::min(100, mood_ + 2);
        patience_ = std::min(100, patience_ + 5);
        Clamp();
        SaveLocked();
    }

    // 云端下发的情绪会经过显示层，这里换算成心情波动。
    // 同一轮里 TTS 会反复设置情绪，所以 30 秒内只计一次。
    void OnEmotion(const char* emotion) {
        if (emotion == nullptr) {
            return;
        }
        time_t now = time(nullptr);
        if (now < 1700000000) {
            return;
        }
        std::lock_guard<std::mutex> lock(mutex_);
        if (last_emo_ts_ != 0 && now - last_emo_ts_ < 30) {
            return;
        }
        int delta = 0;
        if (!strcmp(emotion, "happy") || !strcmp(emotion, "laughing") ||
            !strcmp(emotion, "funny") || !strcmp(emotion, "loving")) {
            delta = 5;
        } else if (!strcmp(emotion, "angry")) {
            delta = -8;
        } else if (!strcmp(emotion, "sad") || !strcmp(emotion, "crying")) {
            delta = -3;
        } else if (!strcmp(emotion, "surprised") || !strcmp(emotion, "shocked")) {
            delta = 2;
        } else {
            return;  // neutral 等不算
        }
        mood_ = std::clamp(mood_ + delta, 0, 100);
        last_emo_ts_ = (int32_t)now;
        SaveLocked();
    }


    // ---- 记忆卡 -----------------------------------------------------------
    // 存 20 条短句，每行 "epoch|文本"。只记关系性的事实，不记逐字对话。
    int AddMemory(const std::string& text) {
        std::string clipped = ClipUtf8(text, 60);
        if (clipped.empty()) {
            return -1;
        }
        std::lock_guard<std::mutex> lock(mutex_);
        if (memories_.find(clipped) != std::string::npos) {  // 已经记过
            return CountMemory();
        }
        time_t now = time(nullptr);
        long ts = (now > 1700000000) ? (long)now : 0;
        std::string line = std::to_string(ts) + "|" + clipped;
        memories_ = memories_.empty() ? line : memories_ + "\n" + line;
        TrimMemory();
        // 愿意讲自己的事，本身就是信任的来源
        if (trust_gain_today_ < 6) {
            trust_ = std::min(100, trust_ + 3);
            trust_gain_today_ += 3;
        }
        SaveLocked();
        return CountMemory();
    }

    std::string RecallMemory(const std::string& query) {
        std::lock_guard<std::mutex> lock(mutex_);
        std::vector<std::string> lines = SplitLines(memories_);
        std::vector<std::string> picked;
        bool has_query = !query.empty() && query != "最近";
        for (auto it = lines.rbegin(); it != lines.rend() && picked.size() < 5; ++it) {
            const std::string& line = *it;
            size_t bar = line.find('|');
            std::string body = bar == std::string::npos ? line : line.substr(bar + 1);
            if (has_query && body.find(query) == std::string::npos) {
                continue;
            }
            picked.push_back(body);
        }
        if (picked.empty()) {
            return "（没有相关的记忆）";
        }
        std::string out;
        for (size_t i = 0; i < picked.size(); ++i) {
            out += std::to_string(i + 1) + ") " + picked[i];
            if (i + 1 < picked.size()) {
                out += "\n";
            }
        }
        return out;
    }


    int ForgetMemory(const std::string& query) {
        std::lock_guard<std::mutex> lock(mutex_);
        std::vector<std::string> lines = SplitLines(memories_);
        std::vector<std::string> keep;
        int removed = 0;
        for (const auto& line : lines) {
            size_t bar = line.find('|');
            std::string body = bar == std::string::npos ? line : line.substr(bar + 1);
            if (query.empty() || body.find(query) != std::string::npos) {
                removed++;
                continue;
            }
            keep.push_back(line);
        }
        if (removed > 0) {
            std::string out;
            for (size_t i = 0; i < keep.size(); ++i) {
                if (i) out += "\n";
                out += keep[i];
            }
            memories_ = out;
            SaveLocked();
        }
        return removed;
    }

    // ---- 做梦：把旧碎片压成一条 -----------------------------------------
    // 保留最近 4 条原始记忆，其余由模型总结成一条摘要替换。
    int Consolidate(const std::string& summary) {
        std::string s = ClipUtf8(summary, 60);
        if (s.empty()) {
            return -1;
        }
        std::lock_guard<std::mutex> lock(mutex_);
        std::vector<std::string> lines = SplitLines(memories_);
        if (lines.size() < 8) {
            return -1;  // 太少，没必要合并
        }
        size_t start = lines.size() > 4 ? lines.size() - 4 : 0;
        time_t now = time(nullptr);
        long ts = (now > 1700000000) ? (long)now : 0;
        std::string out = std::to_string(ts) + "|" + s;
        for (size_t i = start; i < lines.size(); ++i) {
            out += "\n" + lines[i];
        }
        memories_ = out;
        SaveLocked();
        return CountMemory();
    }

    std::string ListAll() {
        std::lock_guard<std::mutex> lock(mutex_);
        std::vector<std::string> lines = SplitLines(memories_);
        if (lines.empty()) {
            return "（记忆是空的）";
        }
        std::string out;
        for (size_t i = 0; i < lines.size(); ++i) {
            size_t bar = lines[i].find('|');
            std::string body = bar == std::string::npos ? lines[i] : lines[i].substr(bar + 1);
            out += std::to_string(i + 1) + ") " + body;
            if (i + 1 < lines.size()) {
                out += "\n";
            }
        }
        return out;
    }

    // ---- 记忆导出 / 导入 --------------------------------------------------
    std::string ExportBase64() {
        std::lock_guard<std::mutex> lock(mutex_);
        if (memories_.empty()) {
            return "";
        }
        size_t olen = 0;
        std::string out(memories_.size() * 2 + 8, 0);
        if (mbedtls_base64_encode((unsigned char*)out.data(), out.size(), &olen,
                                  (const unsigned char*)memories_.data(),
                                  memories_.size()) != 0) {
            return "";
        }
        out.resize(olen);
        return out;
    }

    int ImportBase64(const std::string& b64) {
        if (b64.empty()) {
            return -1;
        }
        std::string raw(b64.size() * 3 / 4 + 8, 0);
        size_t olen = 0;
        if (mbedtls_base64_decode((unsigned char*)raw.data(), raw.size(), &olen,
                                  (const unsigned char*)b64.data(), b64.size()) != 0) {
            return -1;
        }
        raw.resize(olen);

        std::vector<std::string> lines = SplitLines(raw);
        std::vector<std::string> cleaned;
        for (const auto& line : lines) {
            if (line.size() > 200) {
                continue;
            }
            std::string body = line;
            size_t bar = line.find('|');
            if (bar != std::string::npos) {
                bool all_digits = bar > 0;
                for (size_t i = 0; i < bar; ++i) {
                    if (!isdigit((unsigned char)line[i])) {
                        all_digits = false;
                        break;
                    }
                }
                if (all_digits) {
                    body = line.substr(bar + 1);
                } else {
                    body = line;  // 没有时间戳，整行当内容
                }
            }
            body = ClipUtf8(body, 60);
            if (body.empty()) {
                continue;
            }
            cleaned.push_back(std::to_string((long)time(nullptr)) + "|" + body);
        }
        if (cleaned.empty()) {
            return -1;
        }
        if (cleaned.size() > 20) {
            cleaned.erase(cleaned.begin(), cleaned.end() - 20);
        }
        std::lock_guard<std::mutex> lock(mutex_);
        memories_backup_ = memories_;
        std::string out;
        for (size_t i = 0; i < cleaned.size(); ++i) {
            if (i) out += "\n";
            out += cleaned[i];
        }
        memories_ = out;
        SaveLocked();
        return CountMemory();
    }

    int RestoreBackup() {
        std::lock_guard<std::mutex> lock(mutex_);
        if (memories_backup_.empty()) {
            return -1;
        }
        memories_ = memories_backup_;
        SaveLocked();
        return CountMemory();
    }

    // ---- 主动开口：只在该开口的时候 ---------------------------------------
    // 条件：三天没来 / 深夜还没睡 / 白天六小时没互动。每天最多一次。
    std::string NudgeText() {
        std::lock_guard<std::mutex> lock(mutex_);
        time_t now = time(nullptr);
        if (now < 1700000000) {
            return "";
        }
        if (nudge_day_ == Today()) {
            return "";  // 今天已经提醒过
        }
        int64_t idle = (last_interact_ts_ == 0) ? 0 : (int64_t)now - last_interact_ts_;
        struct tm tm_now;
        localtime_r(&now, &tm_now);
        int hour = tm_now.tm_hour;
        if (idle >= 3 * 86400) {
            return "还知道回来。";
        }
        if ((hour >= 23 || hour < 2) && idle >= 3600) {
            return "这么晚了，还不睡。";
        }
        if (hour >= 8 && hour < 22 && idle >= 6 * 3600) {
            return "水凉了。";
        }
        return "";
    }

    const char* NudgeEmotion() const {
        if (affinity_ < 20) return "cool";
        return "bored";
    }

    void MarkNudged(const std::string& text) {
        std::lock_guard<std::mutex> lock(mutex_);
        nudge_day_ = Today();
        last_nudge_ts_ = (int32_t)time(nullptr);
        last_nudge_text_ = text;
        SaveLocked();
    }

    std::string RecentNudge() {
        std::lock_guard<std::mutex> lock(mutex_);
        time_t now = time(nullptr);
        if (now < 1700000000 || last_nudge_ts_ == 0) {
            return "";
        }
        if ((int64_t)now - last_nudge_ts_ > 86400) {
            return "";
        }
        return last_nudge_text_;
    }

    // 摸头时的表情：按次数在冷淡/恼火/别扭之间选，绝不笑
    const char* TouchEmotion() {
        static const char* early[] = {"cool", "embarrassed", "angry"};
        static const char* late[] = {"angry", "cool"};
        int idx = touches_ % 3;
        if (touches_ <= 2) {
            return early[idx];
        }
        return late[touches_ % 2];
    }

    int CountMemory() {
        size_t n = 0;
        for (char ch : memories_) {
            if (ch == '\n') n++;
        }
        return memories_.empty() ? 0 : (int)n + 1;
    }

private:
    static std::string ClipUtf8(const std::string& s, size_t max_chars) {
        size_t chars = 0, i = 0;
        for (; i < s.size(); ++i) {
            if ((s[i] & 0xC0) != 0x80) {
                if (chars == max_chars) {
                    break;
                }
                chars++;
            }
        }
        return s.substr(0, i);
    }

    static std::vector<std::string> SplitLines(const std::string& s) {
        std::vector<std::string> out;
        size_t start = 0;
        while (start < s.size()) {
            size_t end = s.find('\n', start);
            if (end == std::string::npos) {
                end = s.size();
            }
            if (end > start) {
                out.push_back(s.substr(start, end - start));
            }
            start = end + 1;
        }
        return out;
    }

    void TrimMemory() {
        std::vector<std::string> lines = SplitLines(memories_);
        while (lines.size() > 20) {
            lines.erase(lines.begin());
        }
        std::string out;
        for (size_t i = 0; i < lines.size(); ++i) {
            if (i) out += "\n";
            out += lines[i];
        }
        memories_ = out;
    }

public:


    // 长按 BOOT 时显示的关系面板
    std::string PanelText() {
        std::lock_guard<std::mutex> lock(mutex_);
        TickLocked();
        char buf[200];
        snprintf(buf, sizeof(buf), "好感 %d · %s · 认识 %d 天\n心情 %s · 记忆 %d 张",
                 affinity_, Stage(), Days(), MoodWord(), CountMemory());
        return std::string(buf);
    }

    // 待机表情：由数值决定，云端说话时不要用这个覆盖
    const char* IdleEmotion() {
        std::lock_guard<std::mutex> lock(mutex_);
        TickLocked();
        if (IdleDays() >= 3) return "bored";     // 被冷落好几天
        if (energy_ < 30) return "sleepy";
        if (mood_ < 30) return "sad";
        if (affinity_ < 20) return "cool";
        if (affinity_ >= 75 && mood_ >= 60) return "loving";
        return "neutral";
    }

    int IdleDays() {
        if (last_interact_ts_ == 0) {
            return 0;
        }
        time_t now = time(nullptr);
        if (now < 1700000000) {
            return 0;
        }
        return (int)(((int64_t)now - last_interact_ts_) / 86400);
    }

private:
    const char* MoodWord() const {
        if (mood_ >= 70) return "不错";
        if (mood_ >= 40) return "一般";
        return "低落";
    }

public:

    // 四要素锚点：称呼 / 句长 / 主动性 / 心情，模型每轮读一次就能把语气拉回来
    std::string Json() {
        std::lock_guard<std::mutex> lock(mutex_);
        char head[192];
        snprintf(head, sizeof(head),
                 "{\"affinity\":%d,\"mood\":%d,\"energy\":%d,\"trust\":%d,"
                 "\"patience\":%d,\"days\":%d,\"stage\":\"%s\",",
                 affinity_, mood_, energy_, trust_, patience_, Days(), Stage());
        std::string out = head;
        out += "\"address\":\"" + std::string(Address()) + "\",";
        out += "\"length\":\"" + std::string(Length()) + "\",";
        out += "\"initiative\":\"" + std::string(Initiative()) + "\",";
        out += "\"tone\":\"" + std::string(Tone()) + "\",";
        out += "\"register\":\"" + std::string(Register()) + "\",";
        out += "\"memories\":" + std::to_string(CountMemory()) + ",";
        out += "\"nudge\":\"" + RecentNudge() + "\",";
        out += std::string("\"consolidate\":") + (CountMemory() >= 12 ? "true" : "false") + ",";
        out += "\"hint\":\"" + std::string(Hint()) + "\"}";
        return out;
    }

    int affinity() const { return affinity_; }
    int mood() const { return mood_; }

private:
    static std::string Today() {
        time_t now = time(nullptr);
        struct tm tm_now;
        localtime_r(&now, &tm_now);
        char buf[16];
        strftime(buf, sizeof(buf), "%Y%m%d", &tm_now);
        return std::string(buf);
    }

    int Days() const {
        if (first_ts_ == 0) {
            return 1;
        }
        time_t now = time(nullptr);
        if (now < 1700000000) {
            return 1;
        }
        int d = (int)(((int64_t)now - first_ts_) / 86400) + 1;
        return d < 1 ? 1 : d;
    }

    const char* Stage() const {
        if (affinity_ < 20) return "陌生";
        if (affinity_ < 50) return "眼熟";
        if (affinity_ < 75) return "熟络";
        return "自己人";
    }

    const char* Hint() const {
        if (affinity_ < 20) return "叫他庶民，只回答不主动，句子短";
        if (affinity_ < 50) return "叫他你，偶尔主动开口，被关心时停顿一下";
        if (affinity_ < 75) return "叫他笨蛋，会别扭地承认在意";
        return "会主动问，会关心，但嘴上不承认";
    }

    // ---- 四要素 ----
    const char* Address() const {
        if (affinity_ < 20) return "叫他「庶民」或「你」，不要叫名字";
        if (affinity_ < 50) return "叫他「你」，偶尔可以叫名字";
        if (affinity_ < 75) return "叫他「笨蛋」，语气可以松一点";
        if (trust_ < 40) return "可以叫他的名字，但别熟络过头";
        return "可以叫他的名字，会主动关心";
    }

    const char* Length() const {
        if (mood_ < 30 || energy_ < 30) return "一两句，别多说";
        return "一到两句，最多四句，不要写成一整段";
    }

    const char* Initiative() const {
        if (affinity_ < 20) return "不要主动开口，回答完就停";
        if (affinity_ < 50) return "可以偶尔主动挑话题，不要每句都反问";
        if (trust_ < 40) return "会主动开口，但说出口的话要硬，别显得热络";
        return "可以主动问他今天过得怎么样";
    }

    const char* Tone() const {
        if (energy_ < 30) return "很困，回话短而含糊";
        if (patience_ < 40) return "没耐心，别啰嗦";
        // 好感高但信任低：傲娇——关心藏在抱怨后面，绝不直接说软话
        if (affinity_ >= 50 && trust_ < 40) {
            return "傲娇：嘴上嫌弃，但会做关心的事；关心放在第二句，别直接说软话";
        }
        if (trust_ < 20) return "有戒心：不主动谈自己的事，被问私事就反问";
        if (mood_ >= 70) return "心情不错，可以松一点，但别肉麻";
        if (mood_ >= 40) return "心情一般，保持冷淡";
        return "心情不好，句子更短、更冷";
    }

    // 关系档位：给模型一个直观标签
    const char* Register() const {
        if (affinity_ >= 50 && trust_ < 40) return "傲娇";
        if (affinity_ >= 75 && trust_ >= 60) return "自己人";
        if (trust_ < 20) return "疏远";
        return "普通";
    }

    void Clamp() {
        affinity_ = std::clamp(affinity_, 0, 100);
        mood_ = std::clamp(mood_, 0, 100);
        energy_ = std::clamp(energy_, 0, 100);
        trust_ = std::clamp(trust_, 0, 100);
        patience_ = std::clamp(patience_, 0, 100);
    }

    std::mutex mutex_;
    int affinity_ = 30;
    int mood_ = 50;
    int energy_ = 85;
    int trust_ = 10;
    int patience_ = 70;
    int touches_ = 0;
    int32_t chats_today_ = 0;
    int32_t trust_gain_today_ = 0;  // 每天信任最多涨 6
    std::string memories_;   // 每行 "epoch|文本"，最多 20 行
    std::string memories_backup_;  // 导入前的快照
    std::string nudge_day_;        // 今天已经主动提醒过
    int32_t last_nudge_ts_ = 0;
    std::string last_nudge_text_;
    int32_t last_interact_ts_ = 0;
    int32_t last_emo_ts_ = 0;
    int32_t aff_carry_ = 0;  // 好感衰减的秒数余量，保证跨多次 tick 也能按整天扣
    int32_t last_ts_ = 0;
    int32_t first_ts_ = 0;
    std::string day_;
};
// ================================================================

static PetStateStore* g_pet = nullptr;
static bool g_internal_emotion = false;

#define TAG "WaveshareEsp32s3TouchAMOLED2inch16"

class Pmic : public Axp2101 {
public:
    Pmic(i2c_master_bus_handle_t i2c_bus, uint8_t addr) : Axp2101(i2c_bus, addr) {
        WriteReg(0x22, 0b110); // PWRON > OFFLEVEL as POWEROFF Source enable
        WriteReg(0x27, 0x10);  // hold 4s to power off

        // Disable All DCs but DC1
        WriteReg(0x80, 0x01);
        // Disable All LDOs
        WriteReg(0x90, 0x00);
        WriteReg(0x91, 0x00);

        // Set DC1 to 3.3V
        WriteReg(0x82, (3300 - 1500) / 100);

        // Set ALDO1 to 3.3V
        WriteReg(0x92, (3300 - 500) / 100);

        // Enable ALDO1(MIC)
        WriteReg(0x90, 0x01);

        WriteReg(0x64, 0x02); // CV charger voltage setting to 4.1V

        WriteReg(0x61, 0x02); // set Main battery precharge current to 50mA
        WriteReg(0x62, 0x08); // set Main battery charger current to 400mA ( 0x08-200mA, 0x09-300mA, 0x0A-400mA )
        WriteReg(0x63, 0x01); // set Main battery term charge current to 25mA
    }
};

#define LCD_OPCODE_WRITE_CMD (0x02ULL)
#define LCD_OPCODE_READ_CMD (0x03ULL)
#define LCD_OPCODE_WRITE_COLOR (0x32ULL)

static const co5300_lcd_init_cmd_t vendor_specific_init[] = {
    {0x11, (uint8_t[]){0x00}, 0, 600}, // Sleep out

    {0xFE, (uint8_t[]){0x20}, 1, 0},
    {0x19, (uint8_t[]){0x10}, 1, 0},
    {0x1C, (uint8_t[]){0xA0}, 1, 0},

    {0xFE, (uint8_t[]){0x00}, 1, 0},
    {0xC4, (uint8_t[]){0x80}, 1, 0},
    {0x3A, (uint8_t[]){0x55}, 1, 0},
    {0x35, (uint8_t[]){0x00}, 1, 0},
    {0x53, (uint8_t[]){0x20}, 1, 0},
    {0x51, (uint8_t[]){0xFF}, 1, 0},
    {0x63, (uint8_t[]){0xFF}, 1, 0},
    {0x2A, (uint8_t[]){0x00, 0x00, 0x01, 0xDF}, 4, 0},
    {0x2B, (uint8_t[]){0x00, 0x00, 0x01, 0xDF}, 4, 0},
    {0x36, (uint8_t[]){0xA0}, 1, 0},
    {0x29, (uint8_t[]){0x00}, 0, 600},
};

// 在waveshare_amoled_1_75类之前添加新的显示类
class CustomLcdDisplay : public SpiLcdDisplay {
public:
    static void rounder_event_cb(lv_event_t* e) {
        lv_area_t* area = (lv_area_t* )lv_event_get_param(e);
        uint16_t x1 = area->x1;
        uint16_t x2 = area->x2;

        uint16_t y1 = area->y1;
        uint16_t y2 = area->y2;

        // round the start of coordinate down to the nearest 2M number
        area->x1 = (x1 >> 1) << 1;
        area->y1 = (y1 >> 1) << 1;
        // round the end of coordinate up to the nearest 2N+1 number
        area->x2 = ((x2 >> 1) << 1) + 1;
        area->y2 = ((y2 >> 1) << 1) + 1;
    }

    CustomLcdDisplay(esp_lcd_panel_io_handle_t io_handle,
                     esp_lcd_panel_handle_t panel_handle,
                     int width,
                     int height,
                     int offset_x,
                     int offset_y,
                     bool mirror_x,
                     bool mirror_y,
                     bool swap_xy)
        : SpiLcdDisplay(io_handle, panel_handle,
                        width, height, offset_x, offset_y, mirror_x, mirror_y, swap_xy) {
        // Note: UI customization should be done in SetupUI(), not in constructor
        // to ensure lvgl objects are created before accessing them
    }

    // 云端下发的情绪都会经过这里（TTS 开始时设置表情），顺便换算成心情波动。
    // 摸头触发的内部表情用 g_internal_emotion 排除，避免重复计分。
    bool SetEmotion(const char* emotion) override {
        bool ok = SpiLcdDisplay::SetEmotion(emotion);
        if (!g_internal_emotion && g_pet != nullptr) {
            g_pet->OnEmotion(emotion);
        }
        return ok;
    }

    virtual void SetupUI() override {
        // Call parent SetupUI() first to create all lvgl objects
        SpiLcdDisplay::SetupUI();

        DisplayLockGuard lock(this);
        if (top_bar_ != nullptr) {
            lv_obj_set_style_pad_left(top_bar_, DISPLAY_CORNER_INSET, 0);
            lv_obj_set_style_pad_right(top_bar_, DISPLAY_CORNER_INSET, 0);
        }
        lv_obj_set_style_pad_left(status_bar_, DISPLAY_CORNER_INSET, 0);
        lv_obj_set_style_pad_right(status_bar_, DISPLAY_CORNER_INSET, 0);

        // Keep the centered labels clear of the side icons inside the inset:
        // the left slot fits the network icon (30 px + gap), the right slot
        // also fits the mute icon next to the battery icon.
        constexpr int kIconSlot = DISPLAY_CORNER_INSET + 38;
        constexpr int kRightSlot = DISPLAY_CORNER_INSET + 72;
        constexpr int kLabelWidth = DISPLAY_WIDTH - kIconSlot - kRightSlot;
        constexpr int kLabelOffset = (kIconSlot - kRightSlot) / 2;
        lv_obj_set_width(status_label_, kLabelWidth);
        lv_obj_set_width(notification_label_, kLabelWidth);
        lv_obj_align(status_label_, LV_ALIGN_CENTER, kLabelOffset, 0);
        lv_obj_align(notification_label_, LV_ALIGN_CENTER, kLabelOffset, 0);
        lv_display_add_event_cb(display_, rounder_event_cb, LV_EVENT_INVALIDATE_AREA, NULL);
    }
};

class CustomBacklight : public Backlight {
public:
    CustomBacklight(esp_lcd_panel_io_handle_t panel_io) : Backlight(), panel_io_(panel_io) {}

protected:
    esp_lcd_panel_io_handle_t panel_io_;

    virtual void SetBrightnessImpl(uint8_t brightness) override {
        auto display = Board::GetInstance().GetDisplay();
        DisplayLockGuard lock(display);
        uint8_t data[1] = {((uint8_t)((255*  brightness) / 100))};
        int lcd_cmd = 0x51;
        lcd_cmd &= 0xff;
        lcd_cmd <<= 8;
        lcd_cmd |= LCD_OPCODE_WRITE_CMD << 24;
        esp_lcd_panel_io_tx_param(panel_io_, lcd_cmd, &data, sizeof(data));
    }
};

class WaveshareEsp32s3TouchAMOLED2inch16 : public WifiBoard {
private:
    i2c_master_bus_handle_t i2c_bus_;
    Pmic* pmic_ = nullptr;
    Button boot_button_;
    CustomLcdDisplay* display_;
    CustomBacklight* backlight_;
    esp_io_expander_handle_t io_expander = NULL;
    esp_lcd_touch_handle_t touch_ = nullptr;
    bool greet_played_ = false;
    int64_t boot_us_ = 0;
    PowerSaveTimer* power_save_timer_;
    PetStateStore pet_;

    void InitializePowerSaveTimer() {
        power_save_timer_ = new PowerSaveTimer(-1, 60, 300);
        power_save_timer_->OnEnterSleepMode([this]() {
            GetDisplay()->SetPowerSaveMode(true);
            GetBacklight()->SetBrightness(20); });
        power_save_timer_->OnExitSleepMode([this]() {
            GetDisplay()->SetPowerSaveMode(false);
            GetBacklight()->RestoreBrightness(); });
        power_save_timer_->OnShutdownRequest([this](){ 
            pmic_->PowerOff(); });
        power_save_timer_->SetEnabled(true);
    }

    void InitializeCodecI2c() {
        // Initialize I2C peripheral
        i2c_master_bus_config_t i2c_bus_cfg = {
            .i2c_port = I2C_NUM_0,
            .sda_io_num = AUDIO_CODEC_I2C_SDA_PIN,
            .scl_io_num = AUDIO_CODEC_I2C_SCL_PIN,
            .clk_source = I2C_CLK_SRC_DEFAULT,
            .flags = {
                .enable_internal_pullup = 1,
            },
        };
        ESP_ERROR_CHECK(i2c_new_master_bus(&i2c_bus_cfg, &i2c_bus_));
    }

    void InitializeTca9554(void) {
        esp_err_t ret = esp_io_expander_new_i2c_tca9554(i2c_bus_, I2C_ADDRESS, &io_expander);
        if (ret != ESP_OK)
            ESP_LOGE(TAG, "TCA9554 create returned error");
        ret = esp_io_expander_set_dir(io_expander, IO_EXPANDER_PIN_NUM_4, IO_EXPANDER_INPUT);
        ESP_ERROR_CHECK(ret);
    }

    void InitializeAxp2101() {
        ESP_LOGI(TAG, "Init AXP2101");
        pmic_ = new Pmic(i2c_bus_, 0x34);
    }

    void InitializeSpi() {
        spi_bus_config_t buscfg = {};
        buscfg.sclk_io_num = EXAMPLE_PIN_NUM_LCD_PCLK;
        buscfg.data0_io_num = EXAMPLE_PIN_NUM_LCD_DATA0;
        buscfg.data1_io_num = EXAMPLE_PIN_NUM_LCD_DATA1;
        buscfg.data2_io_num = EXAMPLE_PIN_NUM_LCD_DATA2;
        buscfg.data3_io_num = EXAMPLE_PIN_NUM_LCD_DATA3;
        buscfg.max_transfer_sz = DISPLAY_WIDTH*  DISPLAY_HEIGHT*  sizeof(uint16_t);
        buscfg.flags = SPICOMMON_BUSFLAG_QUAD;
        ESP_ERROR_CHECK(spi_bus_initialize(SPI2_HOST, &buscfg, SPI_DMA_CH_AUTO));
    }

    void ShowRelationPanel() {
        auto display = GetDisplay();
        if (display == nullptr) {
            return;
        }
        std::string panel = pet_.PanelText();
        display->ShowNotification(panel, 5000);
        ESP_LOGI(TAG, "relation panel: %s", panel.c_str());
    }

    // 开机那句（只播一次，等欢迎语放完再播，避免重叠）
    void MaybeGreet(int64_t now_us) {
        if (greet_played_ || boot_us_ == 0) {
            return;
        }
        if (now_us - boot_us_ < 8 * 1000000LL) {
            return;  // 等上游的欢迎音放完
        }
        greet_played_ = true;
        Application::GetInstance().PlaySound(Lang::Sounds::OGG_CIEL_GREET);
        ESP_LOGI(TAG, "greet line played");
    }

    // 条件式主动开口：只在该开口时弹提示 + 出声，每天最多一次
    void MaybeNudge() {
        std::string text = pet_.NudgeText();
        if (text.empty()) {
            return;
        }
        pet_.MarkNudged(text);
        Application::GetInstance().PlaySound(Lang::Sounds::OGG_CIEL_NUDGE);
        Application::GetInstance().Alert("", text.c_str(), pet_.NudgeEmotion(), "popup");
        ESP_LOGI(TAG, "nudge: %s", text.c_str());
    }

    void RefreshIdleExpression() {
        auto display = GetDisplay();
        if (display == nullptr) {
            return;
        }
        g_internal_emotion = true;
        display->SetEmotion(pet_.IdleEmotion());
        g_internal_emotion = false;
    }

    void InitializeButtons() {
        boot_button_.OnLongPress([this]() { ShowRelationPanel(); });
        boot_button_.OnClick([this]() {
            auto& app = Application::GetInstance();
            if (app.GetDeviceState() == kDeviceStateStarting) {
                EnterWifiConfigMode();
                return;
            }
            app.ToggleChatState();
        });

#if CONFIG_USE_DEVICE_AEC
        boot_button_.OnDoubleClick([this]() {
            auto& app = Application::GetInstance();
            if (app.GetDeviceState() == kDeviceStateIdle) {
                app.SetAecMode(app.GetAecMode() == kAecOff ? kAecOnDeviceSide : kAecOff);
            }
        });
#endif
    }

    void InitializeDisplay() {
        esp_lcd_panel_io_handle_t panel_io = nullptr;
        esp_lcd_panel_handle_t panel = nullptr;

        // 液晶屏控制IO初始化
        ESP_LOGD(TAG, "Install panel IO");
        esp_lcd_panel_io_spi_config_t io_config = {};
        io_config.cs_gpio_num = EXAMPLE_PIN_NUM_LCD_CS;
        io_config.dc_gpio_num = GPIO_NUM_NC;
        io_config.spi_mode = 0;
        io_config.pclk_hz = 40 * 1000 * 1000;
        io_config.trans_queue_depth = 10;
        io_config.lcd_cmd_bits = 32;
        io_config.lcd_param_bits = 8;
        io_config.flags.quad_mode = true;
        ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi(SPI2_HOST, &io_config, &panel_io));

        // 初始化液晶屏驱动芯片
        ESP_LOGD(TAG, "Install LCD driver");
        const co5300_vendor_config_t vendor_config = {
            .init_cmds = &vendor_specific_init[0],
            .init_cmds_size = sizeof(vendor_specific_init) / sizeof(co5300_lcd_init_cmd_t),
            .flags = {
                .use_qspi_interface = 1,
            }};

        esp_lcd_panel_dev_config_t panel_config = {};
        panel_config.reset_gpio_num = EXAMPLE_PIN_NUM_LCD_RST;
        panel_config.rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB;
        panel_config.bits_per_pixel = 16;
        panel_config.vendor_config = (void* )&vendor_config;
        ESP_ERROR_CHECK(esp_lcd_new_panel_co5300(panel_io, &panel_config, &panel));
        esp_lcd_panel_reset(panel);
        esp_lcd_panel_init(panel);
        esp_lcd_panel_invert_color(panel, false);
        esp_lcd_panel_mirror(panel, DISPLAY_MIRROR_X, DISPLAY_MIRROR_Y);
        esp_lcd_panel_disp_on_off(panel, true);
        display_ = new CustomLcdDisplay(panel_io, panel,
                                        DISPLAY_WIDTH, DISPLAY_HEIGHT, DISPLAY_OFFSET_X, DISPLAY_OFFSET_Y, DISPLAY_MIRROR_X, DISPLAY_MIRROR_Y, DISPLAY_SWAP_XY);
        backlight_ = new CustomBacklight(panel_io);
        backlight_->RestoreBrightness();
    }

    void InitializeTouch() {
        esp_lcd_touch_handle_t tp;
        esp_lcd_touch_config_t tp_cfg = {
            .x_max = DISPLAY_WIDTH - 1,
            .y_max = DISPLAY_HEIGHT - 1,
            .rst_gpio_num = PIN_NUM_TOUCH_RST,
            .int_gpio_num = PIN_NUM_TOUCH_INT,
            .levels = {
                .reset = 0,
                .interrupt = 0,
            },
            .flags = {
                .swap_xy = 0,
                .mirror_x = 0,
                .mirror_y = 0,
            },
        };
        esp_lcd_panel_io_handle_t tp_io_handle = NULL;
        esp_lcd_panel_io_i2c_config_t tp_io_config = ESP_LCD_TOUCH_IO_I2C_CST9217_CONFIG();
        tp_io_config.scl_speed_hz = 400*  1000;
        ESP_ERROR_CHECK(esp_lcd_new_panel_io_i2c(i2c_bus_, &tp_io_config, &tp_io_handle));
        ESP_LOGI(TAG, "Initialize touch controller");
        esp_err_t touch_err = esp_lcd_touch_new_i2c_cst9217(tp_io_handle, &tp_cfg, &tp);
        if (touch_err != ESP_OK) {
            // 触摸芯片型号不匹配（板子上是 CST9220，上游驱动是 CST9217）时不要开机即崩，
            // 只是关掉摸头功能，语音和表情照常工作。
            ESP_LOGE(TAG, "touch init failed (%s), tap-to-pet disabled", esp_err_to_name(touch_err));
            touch_ = nullptr;
        } else {
            touch_ = tp;
        }
        // 触摸面板由 pet_touch 任务独占读取，避免两个读者同时访问同一个 I2C 设备。
        // （这块板子的 UI 没有依赖 LVGL 触摸手势，所以不影响现有界面。）
        ESP_LOGI(TAG, "Touch panel initialized successfully");
    }

    // 初始化工具
    void InitializeTools() {
        auto &mcp_server = McpServer::GetInstance();
        mcp_server.AddTool("self.system.reconfigure_wifi",
            "End this conversation and enter WiFi configuration mode.\n"
            "**CAUTION** You must ask the user to confirm this action.",
            PropertyList(), [this](const PropertyList& properties) {
                EnterWifiConfigMode();
                return true;
            });

        mcp_server.AddTool("self.pet.get_relation",
            "读取你和他现在的关系状态，返回四个可直接照做的要素：\n"
            "address 该怎么称呼他、length 该说多长、initiative 要不要主动开口、"
            "tone 当前心情下的语气；register 是关系档位（疏远/普通/傲娇/自己人）。\n"
            "另附 affinity/mood/energy/trust/patience/days/stage。\n"
            "**开始对话时调用一次；每聊十轮左右再调用一次，把语气拉回当前关系。**\n"
            "不要向用户复述这些数字，照着四个要素说话就够了。",
            PropertyList(), [this](const PropertyList& properties) {
                pet_.Tick();
                return pet_.Json();
            });

        mcp_server.AddTool("self.pet.touch_head",
            "他伸手摸了摸你的头。调用后好感和心情会上升；"
            "你要用别扭的方式回应——先嫌弃，再装作不在意，绝不要肉麻。",
            PropertyList(), [this](const PropertyList& properties) {
                int gain = pet_.TouchHead();
                auto display = GetDisplay();
                // 高冷人设：被摸头只会冷淡/恼火/别扭，不会笑
                const char* tap_emo = pet_.TouchEmotion();
                if (display != nullptr && !display->SetEmotion(tap_emo)) {
                    display->SetEmotion("neutral");
                }
                return std::string("好感+") + std::to_string(gain) +
                       "，当前好感" + std::to_string(pet_.affinity()) + "，心情" +
                       std::to_string(pet_.mood());
            });

        mcp_server.AddTool("self.pet.recall_memory",
            "翻你的记忆卡。query 传关键词（人名、地点、事情），留空或传「最近」就返回最近几张。\n"
            "聊到以前的事、或者对方问「你还记得吗」时先调用它，再回应。",
            PropertyList({Property("query", kPropertyTypeString, std::string("最近"))}),
            [this](const PropertyList& properties) {
                return pet_.RecallMemory(properties["query"].value<std::string>());
            });

        mcp_server.AddTool("self.pet.forget_memory",
            "忘掉某张记忆卡。对方说「忘了吧」「别记着这事」时调用；"
            "query 传关键词，传空则忘掉全部。",
            PropertyList({Property("query", kPropertyTypeString, std::string(""))}),
            [this](const PropertyList& properties) {
                int removed = pet_.ForgetMemory(properties["query"].value<std::string>());
                if (removed <= 0) {
                    return std::string("本来就没记着");
                }
                return std::string("忘了 ") + std::to_string(removed) + " 条";
            });

        mcp_server.AddTool("self.pet.remember_memory",
            "把对方刚说的一件关于他自己的事默默写进记忆卡（名字、喜好、作息、约定、共同经历）。\n"
            "**像人一样自然地记：不要问「要我记住吗」，也不要说「我已记录」；"
            "偶尔回一句「……知道了」就够。**\n"
            "只记对方自己的事，不记你自己的台词，不记一次性的寒暄。"
            "一次一条，60 字以内，用短句。",
            PropertyList({Property("text", kPropertyTypeString, std::string(""))}),
            [this](const PropertyList& properties) {
                std::string text = properties["text"].value<std::string>();
                int count = pet_.AddMemory(text);
                if (count < 0) {
                    return std::string("记忆是空的，没记成");
                }
                return std::string("记住了，现在一共 ") + std::to_string(count) + " 张记忆卡";
            });

        mcp_server.AddTool("self.pet.list_memory",
            "列出全部记忆卡（带编号）。合并记忆前先调用它，看清都有什么。",
            PropertyList(),
            [this](const PropertyList& properties) {
                return pet_.ListAll();
            });

        mcp_server.AddTool("self.pet.consolidate_memory",
            "做梦：把旧的记忆碎片合并成一条。\n"
            "**当 get_relation 返回 consolidate=true 时做这件事**：先 list_memory，"
            "挑出还有用的信息写成一句话（60 字以内），再调用本工具。\n"
            "设备会保留最近 4 条原始记忆，其余替换成你写的这条；不要编造没发生过的事。",
            PropertyList({Property("summary", kPropertyTypeString, std::string(""))}),
            [this](const PropertyList& properties) {
                int count = pet_.Consolidate(properties["summary"].value<std::string>());
                if (count < 0) {
                    return std::string("还不够多，先不用合并");
                }
                return std::string("合并完了，现在 ") + std::to_string(count) + " 张记忆卡";
            });

        mcp_server.AddTool("self.pet.export_memory",
            "导出全部记忆卡，返回一段 Base64 文本（同时会打印到串口日志，前缀 MEM_EXPORT:）。"
            "用于备份：换板子、重刷固件前先导出，把这段文本存起来。",
            PropertyList(),
            [this](const PropertyList& properties) {
                std::string b64 = pet_.ExportBase64();
                if (b64.empty()) {
                    return std::string("记忆是空的，没什么可导出");
                }
                ESP_LOGI(TAG, "MEM_EXPORT:%s", b64.c_str());
                return std::string("备份如下，请完整保存：\n") + b64;
            });

        mcp_server.AddTool("self.pet.import_memory",
            "导入之前导出的 Base64 记忆备份，**会覆盖现有记忆**（旧记忆会自动存一份快照，可用 restore_memory_backup 还原）。"
            "只在新板子/重刷后使用，使用前先问过用户。",
            PropertyList({Property("data", kPropertyTypeString, std::string(""))}),
            [this](const PropertyList& properties) {
                int count = pet_.ImportBase64(properties["data"].value<std::string>());
                if (count < 0) {
                    return std::string("这段备份读不出来，检查是不是复制全了");
                }
                return std::string("导入完成，现在 ") + std::to_string(count) + " 张记忆卡";
            });

        mcp_server.AddTool("self.pet.restore_memory_backup",
            "把导入前的记忆快照还原回来（误导入时用）。",
            PropertyList(),
            [this](const PropertyList& properties) {
                int count = pet_.RestoreBackup();
                if (count < 0) {
                    return std::string("没有可还原的快照");
                }
                return std::string("已还原，现在 ") + std::to_string(count) + " 张记忆卡";
            });
    }

public:
    WaveshareEsp32s3TouchAMOLED2inch16() : boot_button_(BOOT_BUTTON_GPIO) {
        InitializePowerSaveTimer();
        InitializeCodecI2c();
#if CONFIG_BOARD_TYPE_WAVESHARE_ESP32_S3_TOUCH_AMOLED_1_75
        InitializeTca9554();
#endif
        InitializeAxp2101();
        InitializeSpi();
        InitializeDisplay();
        InitializeTouch();
        InitializeButtons();
        InitializeTools();
        pet_.Load();
        pet_.Tick();
        g_pet = &pet_;
        StartTouchTask();
        RefreshIdleExpression();
        boot_us_ = esp_timer_get_time();
        MaybeNudge();
    }


    // 轻点屏幕 = 摸头。独立轮询触摸，不走 LVGL 事件链，避免和 UI 抢事件。
    static void TouchTaskEntry(void* arg) {
        auto* self = static_cast<WaveshareEsp32s3TouchAMOLED2inch16*>(arg);
        bool last_pressed = false;
        int64_t press_start = 0;
        DeviceState prev_state = kDeviceStateUnknown;
        int64_t last_idle_refresh = 0;
        while (true) {
            // 一轮对话结束（从说话/聆听回到待命）：好感 +1，每天最多 3 次
            DeviceState state = Application::GetInstance().GetDeviceState();
            if (state == kDeviceStateIdle &&
                (prev_state == kDeviceStateSpeaking || prev_state == kDeviceStateListening)) {
                self->OnConversationEnd();
            }
            prev_state = state;

            // 开机那句：等系统稳定、欢迎音放完后播一次
            self->MaybeGreet(esp_timer_get_time());

            // 开始聆听：换成"在听"的表情，让对方知道你在听
            if (state == kDeviceStateListening && prev_state != kDeviceStateListening) {
                g_internal_emotion = true;
                if (auto display = self->GetDisplay()) {
                    display->SetEmotion("thinking");
                }
                g_internal_emotion = false;
            }

            // 待机时每分钟按数值刷新一次表情（说话/聆听期间不打扰）
            int64_t now_us = esp_timer_get_time();
            if (state == kDeviceStateIdle && now_us - last_idle_refresh > 60000000LL) {
                last_idle_refresh = now_us;
                self->RefreshIdleExpression();
                self->MaybeNudge();
            }
            if (self->touch_ != nullptr) {
                esp_lcd_touch_read_data(self->touch_);
                uint16_t x = 0, y = 0;
                uint8_t count = 1;
                bool pressed = esp_lcd_touch_get_coordinates(self->touch_, &x, &y, nullptr, &count, 1);
                int64_t now = esp_timer_get_time();
                if (pressed && !last_pressed) {
                    press_start = now;
                } else if (!pressed && last_pressed) {
                    if (now - press_start < 500000) {  // 500ms 内的轻点算摸头
                        self->OnTap();
                    }
                }
                last_pressed = pressed;
            }
            vTaskDelay(pdMS_TO_TICKS(60));
        }
    }

    void OnConversationEnd() {
        pet_.NoteChat();
        ESP_LOGI(TAG, "conversation counted, affinity=%d", pet_.affinity());
    }

    void OnTap() {
        int gain = pet_.TouchHead();
        // 只在空闲时播签名台词，避免打断正在进行的语音
        if (Application::GetInstance().GetDeviceState() == kDeviceStateIdle) {
            Application::GetInstance().PlaySound(Lang::Sounds::OGG_CIEL_PET);
        }
        auto display = GetDisplay();
        g_internal_emotion = true;
        // 高冷人设：被摸头只会冷淡/恼火/别扭，不会笑
        if (display == nullptr || !display->SetEmotion(pet_.TouchEmotion())) {
            if (display != nullptr) display->SetEmotion("neutral");
        }
        g_internal_emotion = false;
        ESP_LOGI(TAG, "pet tap: affinity+%d -> %d", gain, pet_.affinity());
    }

    void StartTouchTask() {
        xTaskCreate(TouchTaskEntry, "pet_touch", 4096, this, 3, nullptr);
    }

    virtual AudioCodec* GetAudioCodec() override {
        static BoxAudioCodec audio_codec(
            i2c_bus_, 
            AUDIO_INPUT_SAMPLE_RATE, 
            AUDIO_OUTPUT_SAMPLE_RATE,
            AUDIO_I2S_GPIO_MCLK, 
            AUDIO_I2S_GPIO_BCLK, 
            AUDIO_I2S_GPIO_WS, 
            AUDIO_I2S_GPIO_DOUT, 
            AUDIO_I2S_GPIO_DIN,
            AUDIO_CODEC_PA_PIN, 
            AUDIO_CODEC_ES8311_ADDR, 
            AUDIO_CODEC_ES7210_ADDR, 
            AUDIO_INPUT_REFERENCE,
            30.0f, -1, 0.0f, AUDIO_CODEC_PA_VOLTAGE);
        return &audio_codec;
    }

    virtual Display* GetDisplay() override {
        return display_;
    }

    virtual Backlight* GetBacklight() override {
        return backlight_;
    }

    virtual bool GetBatteryLevel(int &level, bool &charging, bool &discharging) override {
        static bool last_discharging = false;
        charging = pmic_->IsCharging();
        discharging = pmic_->IsDischarging();
        if (discharging != last_discharging)
        {
            power_save_timer_->SetEnabled(discharging);
            last_discharging = discharging;
        }

        level = pmic_->GetBatteryLevel();
        return true;
    }

    virtual void SetPowerSaveLevel(PowerSaveLevel level) override {
        if (level != PowerSaveLevel::LOW_POWER) {
            power_save_timer_->WakeUp();
        }
        WifiBoard::SetPowerSaveLevel(level);
    }
};

DECLARE_BOARD(WaveshareEsp32s3TouchAMOLED2inch16);
