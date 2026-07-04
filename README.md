# HNKS25CNTT1_FastAPI_Session01_Ex01

## Giới thiệu
Bài tập này yêu cầu xây dựng một API đăng ký thẻ thành viên VIP (`POST /memberships`) sử dụng FastAPI, SQLAlchemy ORM và MySQL. Mục tiêu là thiết kế một luồng xử lý dữ liệu an toàn, đặc biệt là việc kiểm tra ràng buộc khóa ngoại (Foreign Key) và các ràng buộc nghiệp vụ khác *trước khi* thực hiện thao tác INSERT vào cơ sở dữ liệu, nhằm ngăn chặn lỗi hệ thống và trả về phản hồi chuẩn hóa.

## Các chức năng đã làm
1.  **FastAPI Application**: Khởi tạo ứng dụng FastAPI.
2.  **SQLAlchemy ORM**: Kết nối đến MySQL, định nghĩa các Model `CustomerModel` và `MembershipModel` theo yêu cầu.
3.  **Endpoint `POST /memberships`**: Xây dựng API cho phép đăng ký thẻ thành viên.
4.  **Kiểm tra Khóa Ngoại (Foreign Key)**: Trước khi thêm mới thẻ thành viên, hệ thống thực hiện kiểm tra sự tồn tại của `customer_id` trong bảng `customers` bằng câu lệnh `SELECT`.
    *   Nếu `customer_id` không tồn tại, trả về lỗi `404 Not Found`.
5.  **Kiểm tra Ràng buộc Duy nhất (Unique Constraint)**: Kiểm tra xem `card_number` đã tồn tại trong bảng `memberships` hay chưa bằng câu lệnh `SELECT`.
    *   Nếu `card_number` đã tồn tại, trả về lỗi `400 Bad Request`.
6.  **Thêm mới dữ liệu an toàn**: Chỉ khi tất cả các điều kiện kiểm tra đều hợp lệ, lệnh `INSERT` mới được thực hiện (`db.add()`, `db.commit()`, `db.refresh()`).
7.  **Xử lý lỗi tập trung**: Sử dụng `raise HTTPException` và một `exception_handler` tùy chỉnh để đảm bảo tất cả phản hồi lỗi và thành công đều tuân thủ cấu trúc JSON 6 trường thống nhất.
8.  **Quản lý Session**: Đảm bảo `db.close()` được gọi trong khối `finally` để giải phóng kết nối cơ sở dữ liệu.
9.  **Tuân thủ ràng buộc**: Chỉ sử dụng `SELECT` (`.first()`) và `INSERT` (`.add()`), tuyệt đối không sử dụng `UPDATE`, `DELETE` hoặc các thao tác tìm kiếm nâng cao khác.

## Phần 1: Luồng dữ liệu

**Mô tả chi tiết luồng Request khi Client gửi dữ liệu tạo thẻ thành viên:**

1.  **Client gửi Request**: Client (ví dụ: trình duyệt hoặc ứng dụng) gửi một HTTP POST request đến `/memberships` với body chứa thông tin `customer_id` và `card_number` (dưới dạng JSON).
    *   **Ví dụ Body**: `{"customer_id": 1, "card_number": "VIP-001"}`

2.  **FastAPI tiếp nhận Request**: FastAPI router chuyển request đến hàm xử lý `create_membership`.

3.  **Khởi tạo Database Session**: Middleware hoặc dependency `get_db` tạo một session làm việc với cơ sở dữ liệu (MySQL) và truyền vào hàm xử lý.

4.  **Kiểm tra tồn tại khách hàng (Foreign Key Constraint Check)**:
    *   **Câu lệnh**: Hệ thống thực hiện một câu lệnh `SELECT` vào bảng `customers` để tìm kiếm khách hàng với `customer_id` được cung cấp:
        `SELECT id FROM customers WHERE id = :customer_id LIMIT 1;`
    *   **Điều kiện 1 (Quyết định):**
        *   **Nếu tìm thấy khách hàng**: `customer` object sẽ được trả về. Luồng tiếp tục sang bước 5.
        *   **Nếu KHÔNG tìm thấy khách hàng**: `customer` là `None`. Hệ thống lập tức kích hoạt `raise HTTPException(status_code=404, detail="Khách hàng không tồn tại trên hệ thống")`. Request bị chặn lại, và `exception_handler` sẽ định dạng lại lỗi thành cấu trúc JSON 6 trường và gửi về Client với mã `404 Not Found`.

5.  **Kiểm tra trùng lặp mã số thẻ (Unique Constraint Check)**:
    *   **Câu lệnh**: Hệ thống thực hiện một câu lệnh `SELECT` vào bảng `memberships` để kiểm tra xem `card_number` đã tồn tại hay chưa:
        `SELECT id FROM memberships WHERE card_number = :card_number LIMIT 1;`
    *   **Điều kiện 2 (Quyết định):**
        *   **Nếu tìm thấy thẻ thành viên trùng**: `existing_membership` object sẽ được trả về. Hệ thống lập tức kích hoạt `raise HTTPException(status_code=400, detail="Mã số thẻ thành viên này đã được sử dụng")`. Request bị chặn lại, và `exception_handler` sẽ định dạng lại lỗi thành cấu trúc JSON 6 trường và gửi về Client với mã `400 Bad Request`.
        *   **Nếu KHÔNG tìm thấy thẻ thành viên trùng**: `existing_membership` là `None`. Luồng tiếp tục sang bước 6.

6.  **Thực hiện INSERT (Tạo mới dữ liệu)**:
    *   **Điều kiện 3 (Quyết định cho phép gọi db.add()):** Vì cả hai điều kiện kiểm tra trên đều đã vượt qua thành công, hệ thống tạo một đối tượng `MembershipModel` mới với `customer_id` và `card_number` đã được xác thực.
    *   **Câu lệnh**: Thực hiện thêm đối tượng này vào session:
        `db.add(new_membership)`
    *   **Commit Transaction**: Lưu thay đổi vào cơ sở dữ liệu:
        `db.commit()`
    *   **Refresh Object**: Cập nhật đối tượng `new_membership` với các giá trị được sinh ra từ database (ví dụ: `id`):
        `db.refresh(new_membership)`

7.  **Trả về phản hồi thành công**: Hệ thống xây dựng một phản hồi thành công với mã `201 Created` và cấu trúc JSON 6 trường bao gồm `id`, `card_number`, `customer_id` của thẻ thành viên vừa tạo. Phản hồi này được gửi về Client.

8.  **Đóng Database Session**: Trong khối `finally`, `db.close()` được gọi để đảm bảo session được giải phóng, bất kể request có thành công hay thất bại.

## Hướng dẫn chạy chương trình

### 1. Cài đặt các thư viện cần thiết
```bash
pip install fastapi uvicorn sqlalchemy mysql-connector-python pydantic
```

### 2. Thiết lập cơ sở dữ liệu MySQL
Đảm bảo bạn có một server MySQL đang chạy. Tạo một database mới (ví dụ: `member_db`).

### 3. Cấu hình kết nối Database
Mở file `main.py` và chỉnh sửa `DATABASE_URL` với thông tin kết nối MySQL của bạn:
```python
DATABASE_URL = "mysql+mysqlconnector://user:password@host:port/member_db"
```
Thay `user`, `password`, `host`, `port` bằng thông tin của bạn.

### 4. Chạy ứng dụng FastAPI
Mở terminal tại thư mục chứa `main.py` và chạy lệnh:
```bash
uvicorn main:app --reload
```
Ứng dụng sẽ chạy trên `http://127.0.0.1:8000`.

### 5. Khởi tạo bảng và thêm dữ liệu mẫu (Tùy chọn)
Bạn có thể truy cập endpoint `/init-db` một lần để tạo bảng `customers` và `memberships` cũng như thêm một vài khách hàng mẫu vào bảng `customers`.
Truy cập `http://127.0.0.1:8000/init-db` bằng phương thức GET.

### 6. Sử dụng API với Swagger UI
Truy cập `http://127.0.0.1:8000/docs` để xem tài liệu Swagger UI và kiểm tra API `POST /memberships`.

**Các trường hợp kiểm thử:**
*   **Thành công**: Gửi `customer_id` hợp lệ (ví dụ: 1 hoặc 2) và `card_number` duy nhất (ví dụ: `VIP-003`).
*   **Lỗi khách hàng không tồn tại**: Gửi `customer_id` không tồn tại (ví dụ: 999) và `card_number` bất kỳ.
*   **Lỗi trùng card_number**: Gửi `customer_id` hợp lệ và `card_number` đã tồn tại (ví dụ: `VIP-001`).
