/* What HarfBuzz's wasm shaper needs from a WebAssembly runtime, under wasm-micro-runtime's names.
 * Here the runtime is the browser itself: ../../docs/chess.js provides these functions. */
#pragma once
#include <stdint.h>
#include <stdbool.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct WM *wasm_module_t; typedef struct WI *wasm_module_inst_t; typedef struct WE *wasm_exec_env_t; typedef struct WF *wasm_function_inst_t; typedef struct WT *wasm_memory_type_t;
typedef struct { const char *symbol; void *func_ptr; const char *signature; void *attachment; } NativeSymbol;
typedef enum { Alloc_With_Pool, Alloc_With_Allocator, Alloc_With_System_Allocator } mem_alloc_type_t;
typedef union { struct { void *heap_buf; uint32_t heap_size; } pool; struct { void *malloc_func, *realloc_func, *free_func; } allocator; } MemAllocOption;
typedef struct { mem_alloc_type_t mem_alloc_type; MemAllocOption mem_alloc_option; const char *native_module_name; NativeSymbol *native_symbols; uint32_t n_native_symbols; } RuntimeInitArgs;
typedef struct { uint32_t default_stack_size, host_managed_heap_size, max_memory_pages; } InstantiationArgs;
typedef enum { WASM_IMPORT_EXPORT_KIND_FUNC, WASM_IMPORT_EXPORT_KIND_TABLE, WASM_IMPORT_EXPORT_KIND_MEMORY, WASM_IMPORT_EXPORT_KIND_GLOBAL } wasm_import_export_kind_t;
typedef struct { const char *name; wasm_import_export_kind_t kind; union { wasm_memory_type_t memory_type; } u; } wasm_export_t;
typedef uint8_t wasm_valkind_t; enum { WASM_I32 };
typedef struct { wasm_valkind_t kind; uint8_t pad[7]; union { int32_t i32; int64_t i64; } of; } wasm_val_t;
enum { WASM_LOG_LEVEL_FATAL = 0 };
#define HOST(ret, name) __attribute__((import_module("runtime"), import_name(#name))) ret name
HOST(bool, wasm_runtime_full_init)(RuntimeInitArgs *);
HOST(void, wasm_runtime_set_log_level)(int);
HOST(wasm_module_t, wasm_runtime_load)(uint8_t *, uint32_t, char *, uint32_t);
HOST(void, wasm_runtime_unload)(wasm_module_t);
HOST(int32_t, wasm_runtime_get_export_count)(wasm_module_t);
HOST(void, wasm_runtime_get_export_type)(wasm_module_t, int32_t, wasm_export_t *);
HOST(uint32_t, wasm_memory_type_get_max_page_count)(wasm_memory_type_t);
HOST(wasm_module_inst_t, wasm_runtime_instantiate_ex)(wasm_module_t, const InstantiationArgs *, char *, uint32_t);
HOST(void, wasm_runtime_deinstantiate)(wasm_module_inst_t);
HOST(wasm_exec_env_t, wasm_runtime_create_exec_env)(wasm_module_inst_t, uint32_t);
HOST(void, wasm_runtime_destroy_exec_env)(wasm_exec_env_t);
HOST(wasm_module_inst_t, wasm_runtime_get_module_inst)(wasm_exec_env_t);
HOST(void, wasm_runtime_set_custom_data)(wasm_module_inst_t, void *);
HOST(void *, wasm_runtime_get_custom_data)(wasm_module_inst_t);
HOST(wasm_function_inst_t, wasm_runtime_lookup_function)(wasm_module_inst_t, const char *);
HOST(bool, wasm_runtime_call_wasm_a)(wasm_exec_env_t, wasm_function_inst_t, uint32_t, wasm_val_t *, uint32_t, wasm_val_t *);
HOST(const char *, wasm_runtime_get_exception)(wasm_module_inst_t);
HOST(void, wasm_runtime_set_exception)(wasm_module_inst_t, const char *);
HOST(uint32_t, wasm_runtime_module_malloc)(wasm_module_inst_t, uint32_t, void **);
HOST(uint32_t, wasm_runtime_module_dup_data)(wasm_module_inst_t, const char *, uint32_t);
HOST(void, wasm_runtime_module_free)(wasm_module_inst_t, uint32_t);
HOST(bool, wasm_runtime_validate_app_addr)(wasm_module_inst_t, uint32_t, uint32_t);
HOST(void *, wasm_runtime_addr_app_to_native)(wasm_module_inst_t, uint32_t);
HOST(bool, wasm_runtime_validate_app_str_addr)(wasm_module_inst_t, uint32_t);
#undef HOST
#define validate_app_addr(a, n) wasm_runtime_validate_app_addr(module_inst, a, n)
#define validate_app_str_addr(a) wasm_runtime_validate_app_str_addr(module_inst, a)
#define addr_app_to_native(a) wasm_runtime_addr_app_to_native(module_inst, a)
#ifdef __cplusplus
}
#endif
