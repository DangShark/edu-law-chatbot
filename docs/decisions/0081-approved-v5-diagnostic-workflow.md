# ADR-0081 — v5 diagnostic được user duyệt

Trạng thái: ACCEPTED,13/10/2026. User: “tôi duyệt protocol v5 nhé, hãy làm tiếp đi”.

Protocol [v5](../evaluation/empiriolabs-development-protocol-v5.md), SHA256
`46279c23bfaf5145191001dbe01c579697635b8dbd32c159524ebb5a620b8333`;
lock `tmp/t117/protocol-v5-proposed-r2/protocol-manifest.json`, SHA256
`e0bcf110b472365dcc55e86477e38f615d65fba9cc0cb88551606216656db72a`.
Không sửa locked protocol hoặc machinePENDING_REVIEW; approval sidecar này là
nguồn quyết định. Runtime code/config sau implementation được pin trước live.

Cho phép technical smoke10workflows, development200pairs vàfixed12 có điều kiện
theo v5. Qwen caps320/6400/72,32/workflow; DeepSeek caps720/24,2/input; total7536
physical attempts tối đa, mỗi batch≤8giờ. Dừng config/auth/hash/model drift,
3transport errors liên tiếp hoặc cap/deadline; khôngwholecase retry/best-of.
Smoke không đạt thì không mở development. Errors/NOT_RUN đủ mẫu số.

LEGACY sharedworkflow+T113B, EmpirioLabsQwen4B/temp0/thinkingOFF/webOFF;
judgeDeepSeekofficial/temp0LEGACYprovisional, sourceadjudication riêng. Diagnostic
readiness dùng technicalparity, không yêu cầu promote R1/V3. T109/T116 quality
vẫnOPEN; không webrelease/finalsuperiority từ diagnostic approval. Giữ v4/R1/
gold300/corpus/index/history và không đọc/in.env. Không approve T116E2/E3 từv5.
