#!/usr/bin/env bash
# Yerel ThingsBoard sistem yöneticisi (SYS_ADMIN) parolasını veritabanında sıfırlar.
# Parolayı siz yazarsınız: ekrana, kabuk geçmişine ve dosyaya yazılmaz; yalnızca bcrypt özeti saklanır.
# Kullanım (WSL, root):  bash reset-sysadmin-password.sh [e-posta]   (varsayılan: kurulumdaki SYS_ADMIN, a@gmail.com)
# Geri alma: eski özet /opt/tbsrc/sysadmin-cred-yedek.txt içinde (yalnızca root okur).
set -euo pipefail
EMAIL="${1:-a@gmail.com}"
case "$EMAIL" in *[!A-Za-z0-9@._+-]*|"") echo "e-posta beklenmeyen karakter içeriyor"; exit 1;; esac

read -rsp "Yeni parola: " P1; echo
read -rsp "Yeni parola (tekrar): " P2; echo
[ "$P1" = "$P2" ] || { echo "parolalar uyuşmuyor"; exit 1; }
[ "${#P1}" -ge 8 ] || { echo "parola en az 8 karakter olmalı"; exit 1; }

# Spring BCrypt "$2a$" önekini bekler; "$2b$" aynı algoritma.
HASH=$(P="$P1" python3 -c 'import bcrypt,os;print(bcrypt.hashpw(os.environ["P"].encode(),bcrypt.gensalt(10)).decode().replace("$2b$","$2a$",1))')
unset P1 P2

PSQL=(sudo -u postgres psql -d thingsboard -v ON_ERROR_STOP=1 -At -v e="$EMAIL" -v h="$HASH")
OLD=$("${PSQL[@]}" <<'SQL'
select c.password from user_credentials c join tb_user u on u.id=c.user_id
where u.email = :'e' and u.authority = 'SYS_ADMIN';
SQL
)
[ -n "$OLD" ] || { echo "SYS_ADMIN bulunamadı: $EMAIL (hiçbir şey değişmedi)"; exit 1; }
install -m 600 /dev/null /opt/tbsrc/sysadmin-cred-yedek.txt.tmp
printf '%s %s %s\n' "$(date -Is)" "$EMAIL" "$OLD" > /opt/tbsrc/sysadmin-cred-yedek.txt.tmp
mv /opt/tbsrc/sysadmin-cred-yedek.txt.tmp /opt/tbsrc/sysadmin-cred-yedek.txt

N=$("${PSQL[@]}" <<'SQL' | grep -cx 1 || true  # -x: psql "UPDATE 1" etiketini sayma
update user_credentials set password = :'h', enabled = true
where user_id = (select id from tb_user where email = :'e' and authority = 'SYS_ADMIN')
returning 1;
SQL
)
[ "$N" = "1" ] || { echo "güncelleme başarısız (satır: $N)"; exit 1; }
echo "Parola güncellendi: $EMAIL. http://localhost:8080 adresinden bu e-posta ve yeni parolayla girin."
echo "Giriş olmazsa ThingsBoard'u yeniden başlatın: systemctl restart thingsboard"
