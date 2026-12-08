"""Grant local administrator access to a registered account."""
import argparse
from getpass import getpass
from pathlib import Path

from accounts import AccountError, Accounts, clean_name, credentials
from lab_data import LabData


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest="command", required=True)
    administrator = actions.add_parser("set-admin")
    administrator.add_argument("email")
    create = actions.add_parser("create-account")
    create.add_argument("email")
    create.add_argument("--name", required=True)
    create.add_argument("--admin", action="store_true")
    args = parser.parse_args()
    accounts = Accounts(Path(__file__).resolve().parent / "data" / "accounts.sqlite3")
    accounts.initialize()
    lab = LabData(accounts)
    lab.initialize()
    try:
        if args.command == "create-account":
            password = getpass("Mat khau (it nhat 12 ky tu): ")
            email, password = credentials({"email":args.email,"password":password})
            accounts.register(clean_name(args.name, "họ tên", 100),email,password)
            if args.admin:
                lab.grant_admin(email)
            print("Đã tạo tài khoản.")
            return
        lab.grant_admin(args.email)
    except AccountError as error:
        parser.exit(1, str(error) + "\n")
    print("Đã cấp quyền quản trị. Tải lại trang sau khi đăng nhập.")


if __name__ == "__main__":
    main()
