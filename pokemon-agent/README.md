# pokemon-agent

Một agent AI tự chơi Pokémon LeafGreen bằng đội hình của bạn, theo luật của bạn, còn bạn ngồi xem. Model chạy ngay trên máy, không tốn phí.

## Chạy

```sh
./setup/setup.sh            # một lần đầu trên máy mới: mGBA, thư viện Python, Ollama, model
./play.sh doi-cua-toi.sav   # chơi từ file save (file gốc không bao giờ bị sửa, agent chơi trên bản sao)
./play.sh new               # ván mới
./play.sh resume            # chơi tiếp chỗ đang dở
./play.sh window            # chỉ mở lại cửa sổ
```

Game chỉ chạy khi bạn đã bấm **Continue** và cửa sổ đang mở. Đóng cửa sổ thì khoảng 15 giây sau mọi thứ tắt hẳn: game được lưu, model trả lại bộ nhớ card đồ họa. Chơi tiếp bằng `./play.sh resume`.

**Muốn tự chơi tiếp?** Lấy `agent-saves/doi-cua-toi.sav`: tiến độ của agent dưới dạng file save thường, cùng tên với file gốc, mở được bằng mọi trình giả lập GBA. File được cập nhật khoảng mỗi phút một lần và lúc đóng cửa sổ. Trong trận đấu game không cho lưu, nên nếu đóng giữa trận thì file là lúc ngay trước trận. Bạn đã chơi tiếp trên file đó, hoặc bắt đầu ván khác từ cùng file gốc, thì file cũ được đổi tên chứ không bị ghi đè.

## Thư mục

| | |
|---|---|
| `rules.md` | **Luật** cho agent. Đọc lại trước mỗi quyết định, sửa là có tác dụng ngay |
| `experience.md` | **Kinh nghiệm** chơi, dùng cho mọi lượt và để train sau này |
| `player/` | Agent: vòng quyết định, kỹ năng, kiến thức game, giả lập. Tài liệu kỹ thuật ở [player/README.md](player/README.md) |
| `player/.env` | Công tắc: model, khóa đội, trần level… Bản mẫu là `player/.env.example` |
| `player/logs/` | Dữ liệu từng lượt chơi (xem phần dưới) |
| `dashboard/` | Cửa sổ xem game, đội hình và nhật ký. Màu và phong cảnh lấy từ `../team-tracker` (`themes.js`, `bg/`), đổi theo nơi đang chơi. Font Jersey 15, giấy phép OFL ở `jersey15-license.txt` |
| `roms/`, `saves/` | Chép ROM và file save của bạn vào đây. GitHub chỉ giữ thư mục rỗng |
| `agent-saves/` | File `.sav` do agent chơi ra, tách khỏi `saves/` của bạn. Tự tạo khi chơi, không đưa lên GitHub |
| `setup/` | Cài đặt và khởi động model. `setup.sh` tạo ra `models/`, `ollama/`, `mgba/` ở trong này; GitHub không giữ ba thư mục đó |

ROM phải là **LeafGreen bản US v1.1**.

## Model

`mimo-v2.6:9b` (MiMo-V2.6-Distill-Qwen-9B, giấy phép MIT, bản nén Q4_K_M) chạy bằng Ollama 0.40.26. File nặng 5,6 GB nên không để trên GitHub được. `setup.sh` ghi mã hash của đúng bản đang dùng và link tới bản gốc đầy đủ, là bản cần khi train.

Model dùng tối đa 5 GB VRAM, phần còn lại nằm trong RAM thường. Card đồ họa đang bận thì nó tự lấy ít hơn. Muốn đổi mức này thì ghi khi khởi động, ví dụ `VRAM_MB=3000 ./play.sh resume` (`0` là gần như chỉ dùng RAM). Tốc độ từng mức ghi trong `setup/start-model.sh`.

## Dữ liệu để train

Mỗi lượt chơi nằm trong `player/logs/runs/<thời gian>/`:

- `decisions.jsonl`: từng quyết định, nguyên văn: prompt, công cụ được đưa ra, toàn bộ suy nghĩ và câu trả lời.
- `run.jsonl`: chuyện gì xảy ra sau đó: kết quả từng lệnh, trận đấu, huy hiệu.
- `meta.json`: model, cài đặt và kết quả chung.

Nhật ký trận đấu theo từng save nằm trong `player/logs/journals/`. Gộp mọi quyết định thành file để train:

```sh
cd player && .venv/bin/python -m tools.export_training ../train.jsonl
```

Các lượt trước ngày 2026-12-28 chỉ có `run.jsonl`: suy nghĩ bị cắt ở 1.500 ký tự và không có prompt.

## Nguồn gốc

`player/` phát triển từ [agent-indigo](https://github.com/haggyroth/agent-indigo) của haggyroth (commit 6b1e4d1, giấy phép MIT). Ghi chú bản quyền gốc giữ trong [player/LICENSE](player/LICENSE).

Code của repo theo [giấy phép MIT](../LICENSE). Hình ảnh, dữ liệu và font của bên khác giữ điều khoản riêng, xem [THIRD_PARTY.md](../THIRD_PARTY.md).
