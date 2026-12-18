# Online Food Ordering System: Microservices Flask Activity

This project splits the same eight features of the monolithic food ordering application into **eight independent services and one API gateway**. Each service is its own small Flask application with its own port and its own SQLite database. It matches the slides *From Monolith to Microservices*.

| Feature | Service | Port | Own database |
| --- | --- | --- | --- |
| (entry point) | `api_gateway` | 5000 | none |
| 1. User Management | `user_service` | 5001 | `users.db` |
| 2. Restaurant Management | `restaurant_service` | 5002 | `restaurants.db` |
| 3. Menu Management | `menu_service` | 5003 | `menu.db` |
| 4. Shopping Cart | `cart_service` | 5004 | `cart.db` |
| 5. Order Management | `order_service` | 5005 | `orders.db` |
| 6. Payment Management (demo only) | `payment_service` | 5006 | `payments.db` |
| 7. Order Tracking | `tracking_service` | 5007 | `tracking.db` |
| 8. Delivery Management (demo partner) | `delivery_service` | 5008 | `delivery.db` |

## How the services talk to each other

```
Client -> API Gateway (5000) -> one service
Menu     -> Restaurant   (checks that a restaurant exists when an item is added)
Cart     -> Menu         (gets name and price when an item is added)
Order    -> User, Cart, Tracking   (checks user, reads and clears cart, starts tracking)
Payment  -> Order        (reads the order total; the client never sends an amount)
Tracking -> Delivery     (assigns a partner before "Out for delivery" / "Delivered")
```

No service reads another service's database. They only call each other's APIs. The services also share no code, so each folder can be deployed on its own.

## Requirements

- Python 3.10 or newer, and Git
- A GitHub account (Part C) and a Render account (see the separate guide)

## Part A: Run everything on your computer

1. Extract the ZIP and open the `food_ordering_microservices` folder in VS Code. The terminal must be in the folder containing `run_all.py`.
2. Create a virtual environment and install the packages.

   Windows PowerShell:
   ```powershell
   py -m venv venv
   .\venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```
   macOS / Linux:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
3. Start all nine processes with one command:
   ```bash
   python run_all.py
   ```
   (Or start them one by one, each in its own terminal tab, as in the slides: `python user_service/app.py`, `python restaurant_service/app.py` and so on, then `python api_gateway/app.py`.)
4. Open http://127.0.0.1:5000. The page shows the restaurants and the health of every service. Stop everything with `Ctrl + C`.

## Part B: Test the services

### Automatic test

In a second terminal (with the virtual environment active) run:
```bash
python smoke_test.py
```
It places a complete order through the gateway and prints PASS or FAIL for 15 checks. This works the same on Windows, macOS and Linux.

### By hand with curl (macOS / Linux / Git Bash)

```bash
curl -X POST http://127.0.0.1:5000/api/users -H "Content-Type: application/json" -d '{"name":"Asha","email":"asha@example.com"}'
curl http://127.0.0.1:5000/api/restaurants
curl "http://127.0.0.1:5000/api/menu?restaurant_id=1"
curl -X POST http://127.0.0.1:5000/api/cart/1/items -H "Content-Type: application/json" -d '{"menu_item_id":1,"quantity":2}'
curl -X POST http://127.0.0.1:5000/api/orders -H "Content-Type: application/json" -d '{"user_id":1}'
curl -X POST http://127.0.0.1:5000/api/payments -H "Content-Type: application/json" -d '{"order_id":1}'
curl -X PUT http://127.0.0.1:5000/api/tracking/1 -H "Content-Type: application/json" -d '{"status":"Out for delivery"}'
curl http://127.0.0.1:5000/api/orders/1/summary
```
In Windows PowerShell use `curl.exe` instead of `curl`, and swap the quote styles: wrap the JSON in double quotes and escape the inner ones as `\"`. Using `python smoke_test.py` avoids this problem.

### Gateway or direct

The same data is reachable two ways:
- Through the gateway: `http://127.0.0.1:5000/api/users`
- Directly: `http://127.0.0.1:5001/`

### Gateway routes

| Gateway path | Goes to |
| --- | --- |
| `/api/users/...` | User Service |
| `/api/restaurants/...` | Restaurant Service |
| `/api/menu/...` | Menu Service |
| `/api/cart/<user_id>/...` | Cart Service |
| `/api/orders/...` | Order Service |
| `/api/payments/...` | Payment Service |
| `/api/tracking/...` | Tracking Service |
| `/api/delivery/...` | Delivery Service |
| `/api/health` | health of all services |
| `/api/orders/<id>/summary` | order + payment + tracking + delivery combined |

## Part C: Upload the project to GitHub

1. Create a repository named `food-ordering-microservices` on https://github.com (do not add a README, .gitignore or licence).
2. In the terminal, from the folder containing `run_all.py`:
   ```bash
   git init
   git add .
   git status
   git commit -m "Add microservices food ordering application"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/food-ordering-microservices.git
   git push -u origin main
   ```
3. Refresh the repository page. You should see nine folders (the gateway and eight services), `run_all.py`, `smoke_test.py`, `render.yaml` and `README.md`. The `venv/` folder and the `*.db` files must not be there.

## Part D: Deploy on Render

Follow the separate guide *Microservices Food Ordering: GitHub and Render Deployment Guide*. In short: set a unique prefix in `render.yaml`, create a Blueprint, and Render builds nine web services from this one repository.

## Exercises

1. **Failure isolation.** With everything running, stop only the payment service (close its terminal, or run `python run_all.py` with every name except `payment_service`). Open `/api/health`, `/api/restaurants` and `/api/payments/1`. Which ones still work? Compare with the monolith, where one crash stops everything.
2. **A dependency.** Stop only the delivery service and set an order to "Delivered". What is returned, and why is the status not changed?
3. **Independent change.** In `restaurant_service/app.py` change `Campus Cafe` to `Karunya Food Court`. Delete `restaurants.db`, restart only the restaurant service and refresh the gateway page. Which other services did you have to touch or restart?
4. **Read the summary.** Call `/api/orders/1/summary` and name the four services it calls.
5. **Extend it.** Add a `GET /api/restaurants/<id>/menu` route to the gateway that combines the restaurant and its menu items.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `Address already in use` | An old run is still alive. Stop it, or find the process using that port. |
| `No module named flask` or `requests` | Activate the virtual environment and run `pip install -r requirements.txt`. |
| Gateway shows `service is unavailable` (503) | That service is not running. Check `/api/health` to see which one. |
| `User not found` when ordering | Create a user first and use the returned `id`. |
| `Cart is empty` | Add an item with `POST /api/cart/<user_id>/items` first. |
| Old data keeps appearing | Stop all services and delete the `*.db` files. They are re-created on start. |
| PowerShell blocks `Activate.ps1` | Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again. |

## Why is this microservices and not a monolith?

Each business capability is a separate application with its own process, its own port and its own database, and each can be started, changed and deployed without touching the others. Clients reach them through one gateway. This comes at a price: more processes to run, network calls that can fail, and data that is spread across databases.

## Classroom evidence to submit

- GitHub repository URL
- Screenshot of `python smoke_test.py` showing all checks passed
- Screenshot of the gateway page showing the restaurants and service health
- Screenshot of `/api/health` while one service is stopped
- A short note answering Exercise 1 and explaining why this application is microservices
