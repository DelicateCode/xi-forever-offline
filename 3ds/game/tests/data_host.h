/* Exercise the installer on a real temporary filesystem. Host tests use
 * the platform's SHA-256. The handheld uses its existing mbedTLS PSA API. */
#pragma once
#define CARD "card"
#define PSA_SUCCESS 0
#define PSA_ALG_SHA_256 0
#define psa_crypto_init() 0
#define PSA_HASH_OPERATION_INIT { 0 }
#ifdef _WIN32
#include <direct.h>
#include <windows.h>
#include <bcrypt.h>
#define S_ISREG(m) (((m) & _S_IFMT) == _S_IFREG)
#define S_ISDIR(m) (((m) & _S_IFMT) == _S_IFDIR)
#define mkdir(path, mode) _mkdir(path)
typedef struct { BCRYPT_ALG_HANDLE alg; BCRYPT_HASH_HANDLE hash; } psa_hash_operation_t;
static int psa_hash_setup(psa_hash_operation_t *s, int alg)
{
	(void)alg;
	return BCryptOpenAlgorithmProvider(&s->alg, BCRYPT_SHA256_ALGORITHM, NULL, 0) ||
	       BCryptCreateHash(s->alg, &s->hash, NULL, 0, NULL, 0, 0);
}
static int psa_hash_update(psa_hash_operation_t *s, unsigned char *p, size_t n)
{
	return BCryptHashData(s->hash, p, (ULONG)n, 0) != 0;
}
static int psa_hash_finish(psa_hash_operation_t *s, unsigned char *p, size_t n, size_t *len)
{
	*len = n;
	return BCryptFinishHash(s->hash, p, (ULONG)n, 0) != 0;
}
static void psa_hash_abort(psa_hash_operation_t *s)
{
	if (s->hash) BCryptDestroyHash(s->hash);
	if (s->alg) BCryptCloseAlgorithmProvider(s->alg, 0);
}
#else
#include <openssl/evp.h>
typedef struct { EVP_MD_CTX *hash; } psa_hash_operation_t;
static int psa_hash_setup(psa_hash_operation_t *s, int alg)
{
	(void)alg;
	s->hash = EVP_MD_CTX_new();
	return !s->hash || EVP_DigestInit_ex(s->hash, EVP_sha256(), NULL) != 1;
}
static int psa_hash_update(psa_hash_operation_t *s, unsigned char *p, size_t n)
{
	return EVP_DigestUpdate(s->hash, p, n) != 1;
}
static int psa_hash_finish(psa_hash_operation_t *s, unsigned char *p, size_t n, size_t *len)
{
	unsigned count = 0;
	if (n < 32 || EVP_DigestFinal_ex(s->hash, p, &count) != 1)
		return -1;
	*len = count;
	return 0;
}
static void psa_hash_abort(psa_hash_operation_t *s)
{
	EVP_MD_CTX_free(s->hash);
}
#endif

static int space_available(unsigned long long *bytes, unsigned long *cluster)
{
	*bytes = getenv("LOW_SPACE") ? 1024 : 32ULL << 30;
	*cluster = 32768;
	return 1;
}
