import uuid
from locust import HttpUser, SequentialTaskSet, between, task


class OrderFlow(SequentialTaskSet):

  def on_start(self):

    unique_id = str(uuid.uuid4())[:8]
    username = f"user_{unique_id}"
    email = f"{unique_id}@test.com"
    password = "StrongPassword123"

    resp = self.client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "email": email,
            "full_name": "Load User",
            "role": "buyer",
            "password": password,
        },
    )

    login_resp = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": email,
                "password": password,
            },
        )

    if login_resp.status_code in (200, 201):
      token = login_resp.json().get("access_token")
      if token:
        self.client.headers.update({"Authorization": f"Bearer {token}"})\


  @task
  def get_products(self):
    self.client.get("/api/v1/products/")

  @task
  def add_to_cart(self):
    self.client.post(
        "/api/v1/cart/add", json={"product_id": 1, "quantity": 1}
    )

  @task
  def create_order(self):
    self.client.post("/api/v1/orders/")


class FastDeliveryUser(HttpUser):
  wait_time = between(1, 2)
  tasks = [OrderFlow]
