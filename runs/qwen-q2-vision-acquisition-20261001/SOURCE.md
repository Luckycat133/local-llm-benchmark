# Qwen3.8 Q2 视觉版候选

- 来源：PocketAiHub/Qwen3.8-27B-MLX，仅 `2bit/*`。
- 固定 revision：`dcc3732f8c93ccf5580bf7a55e4ae639a40f194c`。
- 总大小：11,038,993,988 bytes（含配置、分片索引及 tokenizer）。
- 算法：AWQ 校准 + affine Q2/group 32；视觉塔保留 BF16。
- 官方源权重 revision：`1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0`（发布者记录）。
- 发布者标记为 experimental；其文本/图片 smoke 通过、工具调用 3/8、视频时序未通过；不是本地实测成绩。
- 权重只保存在 Hugging Face 用户缓存，不进入项目。下载后先检查文件哈希、三分片、视觉配置与索引；加载、工具调用、图片与视频验收另行串行执行，不能与当前 Bonsai 同时加载。
- 当前范围：准备候选 Q2 视觉版；未下载 OptiQ Q4。
- 原始说明：https://huggingface.co/PocketAiHub/Qwen3.8-27B-MLX
