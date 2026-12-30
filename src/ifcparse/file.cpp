#include "file.h"

#include "logger.h"
#include "utils.h"

#ifdef IFOPSH_WITH_ROCKSDB
#include <rocksdb/convenience.h>
#include <rocksdb/table.h>
#include <rocksdb/utilities/transaction.h>
#include <rocksdb/utilities/transaction_db.h>
#include <rocksdb/version.h>
#include <rocksdb/write_batch.h>
#endif

#include <filesystem>
#include <fstream>
#include <memory>
#include <system_error>
#include <utility>

/*
ifcopenshell::IfcBaseClass* ifcopenshell::impl::rocks_db_file_storage::rocksdb_instance_iterator::operator*() const {
    auto it = storage_->byid_.find(*read_id_());
    if (it != storage_->byid_.end()) {
        // @todo define an implicit std::to_string() in all map adapters with leading 0s
        auto jt = storage_->instance_cache_.find(it->second);
        if (jt != storage_->instance_cache_.end()) {
            return jt->second;
        } else {
            return storage_->assert_existance(it->first, by_name);
        }
    }
}
*/

ifcopenshell::impl::rocks_db_file_storage::rocksdb_types_iterator::value_type const& ifcopenshell::impl::rocks_db_file_storage::rocksdb_types_iterator::operator*() const {
    return storage_->file->schema()->declarations()[*read_id_()];
}

express::base ifcopenshell::impl::rocks_db_file_storage::assert_existance(size_t number, instance_ref r) {
#ifndef IFOPSH_WITH_ROCKSDB
    (void)number;
    (void)r;
#endif
#ifdef IFOPSH_WITH_ROCKSDB
    std::lock_guard<std::mutex> lock(instance_cache_mutex_);
    std::string v;
    if (!get(rocksdb_key::type_record(r == entityinstance_ref, number), &v).ok()) {
        throw exception("Instance #" + std::to_string(number) + " not found");
    }

    if (r == ifcopenshell::impl::rocks_db_file_storage::entityinstance_ref) {
        auto it = instance_cache_.find(number);
        if (it != instance_cache_.end()) {
            return express::base(it->second);
        }
    } else {
        auto it = type_instance_cache_.find(number);
        if (it != type_instance_cache_.end()) {
            return express::base(it->second);
        }
    }

    {
        size_t s;
        memcpy(&s, v.data(), sizeof(size_t));
        if (s >= file->schema()->declarations().size()) {
            throw std::runtime_error("");
        }
        auto decl = file->schema()->declarations()[s];
        bool is_entity = decl->as_entity() != nullptr;
        if (is_entity != (r == entityinstance_ref)) {
            throw std::runtime_error("Incorrect reference");
        }
        // @nb note that in case of type declarations we pass the identity as the number so
        // that we can read back the attributes from the db (we cannot assign to identity).
        auto data = ifcopenshell::make_pointer_type<instance_data>(file, decl, number, rocks_db_attribute_storage{});
        if (r == ifcopenshell::impl::rocks_db_file_storage::entityinstance_ref) {
            instance_cache_.insert({number, data});
        } else {
            type_instance_cache_.insert({number, data});
        }
        return express::base(data);
    }
#else
	throw exception("RocksDB support not compiled in");
#endif
}

namespace {
#ifdef IFOPSH_WITH_ROCKSDB
rocksdb::Status check_rocksdb_status(rocksdb::Status status) {
    if (!status.ok()) {
        throw ifcopenshell::exception(status.ToString());
    }
    return status;
}
#endif
std::unique_ptr<rocksdb::DB> init_db(const std::string& filepath, bool readonly) {
#ifndef IFOPSH_WITH_ROCKSDB
        (void)filepath;
        (void)readonly;
#endif
#ifdef IFOPSH_WITH_ROCKSDB
        rocksdb::Options options;
        // options.disable_auto_compactions = true;
        options.create_if_missing = true;
        options.merge_operator.reset(new ConcatenateIdMergeOperator());
        auto vec = rocksdb::GetSupportedCompressions();
        options.compression = std::find(vec.begin(), vec.end(), rocksdb::kZSTD) != vec.end() ? rocksdb::kZSTD : rocksdb::kNoCompression;

        rocksdb::BlockBasedTableOptions tbo;

        /*
        tbo.block_size = 16 * 1024;
        tbo.filter_policy.reset(rocksdb::NewBloomFilterPolicy(10, false)); // bits/key
        tbo.partition_filters = true;
        tbo.index_type = rocksdb::BlockBasedTableOptions::kHashSearch;
        tbo.cache_index_and_filter_blocks = true;
        tbo.cache_index_and_filter_blocks_with_high_priority = true;
        tbo.pin_top_level_index_and_filter = true;
        */

		// 28: 256MB
		// 29: 512MB
        // 30: 1GB

        auto block_cache = rocksdb::NewLRUCache(1ULL << 30);
        tbo.block_cache = block_cache;

        // rocksdb::CreateDBStatistics();

        options.table_factory.reset(rocksdb::NewBlockBasedTableFactory(tbo));

        rocksdb::Status status;
        std::unique_ptr<rocksdb::DB> db;
        if (readonly) {
#if ROCKSDB_MAJOR > 9 || (ROCKSDB_MAJOR == 9 && ROCKSDB_MINOR >= 11)
            status = rocksdb::DB::OpenForReadOnly(options, filepath, &db);
#else
            rocksdb::DB* raw = nullptr;
            status = rocksdb::DB::OpenForReadOnly(options, filepath, &raw);
            db.reset(raw);
#endif
        } else {
            rocksdb::TransactionDB* native = nullptr;
            status = rocksdb::TransactionDB::Open(options, rocksdb::TransactionDBOptions{}, filepath, &native);
            if (status.ok()) {
                db.reset(native);
            }
        }
        if (!status.ok()) {
            return nullptr;
        }
        return db;
#else
        return nullptr;
#endif
}
}

// @todo naming
ifcopenshell::impl::rocks_db_file_storage::rocks_db_file_storage(const std::string& filepath, ifcopenshell::file* ffile, bool readonly)
    : db(init_db(filepath, readonly)), file(ffile), instance_ids_(this, "i|"), instance_by_name_(&instance_ids_, [this](size_t v) { return assert_existance(v, entityinstance_ref); }), bytype_(this, "t|"), byguid_internal_(this, "g|"), byguid_(&byguid_internal_, [this](size_t v) { return assert_existance(v, entityinstance_ref); }, [](const express::base& v) { return v.id(); }), byref_excl_(this, "v|")
// @todo by_identity is probably not correct here, this mapping is Name -> Identity, so Fn should have access to full pair?
// , byidentity_(&byid_, [this](size_t v) { return assert_existance(v, by_identity); }, [](ifcopenshell::IfcBaseClass* v) { return v->identity(); })
{
    read_only_ = readonly;
#ifdef IFOPSH_WITH_ROCKSDB
    wopts.disableWAL = true;
#endif
}

#ifdef IFOPSH_WITH_ROCKSDB
rocksdb::Status ifcopenshell::impl::rocks_db_file_storage::get(const rocksdb::Slice& key, std::string* value) const {
    auto status = transaction ? transaction->Get(ropts, key, value) : db->Get(ropts, key, value);
    return status.IsNotFound() ? status : check_rocksdb_status(status);
}

void ifcopenshell::impl::rocks_db_file_storage::require_existence(const declaration* decl, size_t key) const {
    if (decl->schema() == &Header_section_schema::get_schema()) {
        return;
    }
    std::string value;
    if (!get(rocksdb_key::type_record(decl->as_entity() != nullptr, key), &value).ok()) {
        throw std::runtime_error("Trying to access deleted instance reference");
    }
}

rocksdb::Status ifcopenshell::impl::rocks_db_file_storage::get_attribute(
    const declaration* decl, size_t key, size_t index, std::string* value) const {
    require_existence(decl, key);
    return get(decl->schema() == &Header_section_schema::get_schema()
                   ? rocksdb_key::header_attribute(decl->name(), index)
                   : rocksdb_key::attribute(decl->as_entity() != nullptr, key, index),
               value);
}

rocksdb::Status ifcopenshell::impl::rocks_db_file_storage::put(const rocksdb::Slice& key, const rocksdb::Slice& value) {
    return check_rocksdb_status(transaction ? transaction->Put(key, value) : db->Put(wopts, key, value));
}

rocksdb::Status ifcopenshell::impl::rocks_db_file_storage::merge(const rocksdb::Slice& key, const rocksdb::Slice& value) {
    return check_rocksdb_status(transaction ? transaction->Merge(key, value) : db->Merge(wopts, key, value));
}

rocksdb::Status ifcopenshell::impl::rocks_db_file_storage::erase(const rocksdb::Slice& key) {
    return check_rocksdb_status(transaction ? transaction->Delete(key) : db->Delete(wopts, key));
}

rocksdb::Iterator* ifcopenshell::impl::rocks_db_file_storage::new_iterator() const {
    return transaction ? transaction->GetIterator(ropts) : db->NewIterator(ropts);
}

void ifcopenshell::impl::rocks_db_file_storage::erase_range(const rocksdb::Slice& begin, const rocksdb::Slice& end, rocksdb::WriteBatch* batch) {
    // Native transactions do not support range tombstones. Collect keys before
    // modifying the indexed transaction, which can invalidate the current key.
    std::vector<std::string> keys;
    {
        std::unique_ptr<rocksdb::Iterator> it(new_iterator());
        for (it->Seek(begin); it->Valid() && it->key().compare(end) < 0; it->Next()) {
            keys.push_back(it->key().ToString());
        }
        check_rocksdb_status(it->status());
    }
    rocksdb::WriteBatch local;
    auto* deletions = batch ? batch : &local;
    for (const auto& key : keys) {
        if (transaction) {
            erase(key);
        } else {
            check_rocksdb_status(deletions->Delete(key));
        }
    }
    if (!transaction && !batch) {
        check_rocksdb_status(db->Write(wopts, &local));
    }
}
#endif

void ifcopenshell::impl::rocks_db_file_storage::begin_transaction() {
#ifdef IFOPSH_WITH_ROCKSDB
    if (read_only_) {
        throw exception("Cannot begin a transaction on a read-only database");
    }
    if (transaction) {
        throw exception("Cannot begin a nested transaction");
    }
    transaction.reset(static_cast<rocksdb::TransactionDB*>(db.get())->BeginTransaction(rocksdb::WriteOptions{}));
#endif
}

void ifcopenshell::impl::rocks_db_file_storage::commit_transaction() {
#ifdef IFOPSH_WITH_ROCKSDB
    if (!transaction) {
        return;
    }
    check_rocksdb_status(transaction->Commit());
    transaction.reset();
#endif
}

void ifcopenshell::impl::rocks_db_file_storage::rollback_transaction() {
#ifdef IFOPSH_WITH_ROCKSDB
    if (!transaction) {
        return;
    }
    check_rocksdb_status(transaction->Rollback());
    transaction.reset();
#endif
}

ifcopenshell::impl::in_memory_file_storage::~in_memory_file_storage() {
#ifndef IFOPSH_SAFE_INSTANCE
    for (const auto& entry : byid_) {
        delete entry.second;
    }
    for (const auto& entry : tbyid_) {
        delete entry.second;
    }
    for (auto data : read_simple_type_instances) {
        delete data;
    }
#endif
}

ifcopenshell::impl::rocks_db_file_storage::~rocks_db_file_storage()
{
    // Release native pending writes and locks before destroying caches or closing DB.
    transaction.reset();
#ifndef IFOPSH_SAFE_INSTANCE
    for (const auto& entry : instance_cache_) {
        delete entry.second;
    }
    for (const auto& entry : type_instance_cache_) {
        delete entry.second;
    }
#endif
#ifdef IFOPSH_WITH_ROCKSDB
    if (db != nullptr) {
        if (!read_only_) {
            rocksdb::FlushOptions flush_options;
            flush_options.allow_write_stall = true;
            flush_options.wait = true; // Wait until flush completes.
            rocksdb::Status s = db->Flush(flush_options);

            // compact entire db
            db->CompactRange(rocksdb::CompactRangeOptions{}, nullptr, nullptr);

            assert(s.ok());
        }

        db->Close();
    }
#endif
}


express::base ifcopenshell::impl::rocks_db_file_storage::instance_by_id(int id)
{
    // @todo rename assert_existance() -> instance_by_id();
    // - no cannot be done, because it needs to differentiate between entity instances and typedecls
    return assert_existance(id, entityinstance_ref);
}

void ifcopenshell::impl::rocks_db_file_storage::process_deletion_inverse(const express::base& inst)
{
#ifndef IFOPSH_WITH_ROCKSDB
    (void)inst;
#endif
#ifdef IFOPSH_WITH_ROCKSDB
    auto id = inst.id();

    {
        // Delete every record referencing inst: all keys under v|<id>|. The
        // exclusive upper bound is the same prefix with its separator
        // incremented; erase_range enumerates visible keys for point deletion.
        const auto prefix = rocksdb_key::inverse_prefix(id);
        const auto upper_bound = rocksdb_key::upper_bound(prefix);

        erase_range(prefix, upper_bound);
    }

    // Delete the records inst contributed through its own attributes: drop
    // its id from the value lists of every instance it references. The values
    // are uint32_t ids, as written by the serializer and register_inverse().
    // This is based on traversal which needs instances to still be contained in the map.
    // another option would be to keep byid intact for the remainder of this loop
    auto entity_attributes = traverse(inst, 1);
    for (auto& entity_attribute : entity_attributes) {
        if (entity_attribute == inst) {
            continue;
        }
        const unsigned int name = entity_attribute.id();
        // Do not update inverses for simple types (which have id()==0 in IfcOpenShell).
        if (name != 0) {
            auto prefix = rocksdb_key::inverse_prefix(name);
            std::vector<std::pair<std::string, std::string>> updates;
            {
                std::unique_ptr<rocksdb::Iterator> it(new_iterator());
                for (it->Seek(prefix); it->Valid() && it->key().starts_with(prefix); it->Next()) {
                    std::string value = it->value().ToString();
                    std::vector<uint32_t> vals(value.size() / sizeof(uint32_t));
                    memcpy(vals.data(), value.data(), value.size());
                    auto removed = std::remove(vals.begin(), vals.end(), (uint32_t)id);
                    if (removed != vals.end()) {
                        vals.erase(removed, vals.end());
                        value.resize(vals.size() * sizeof(uint32_t));
                        memcpy(value.data(), vals.data(), value.size());
                        updates.emplace_back(it->key().ToString(), std::move(value));
                    }
                }
                check_rocksdb_status(it->status());
            }
            // Do not mutate the indexed transaction while borrowing iterator keys.
            for (const auto& update : updates) {
                put(update.first, update.second);
            }
        }
    }
#endif
}

void ifcopenshell::impl::rocks_db_file_storage::erase_instances(const std::vector<uint32_t>& ids)
{
#ifndef IFOPSH_WITH_ROCKSDB
    (void)ids;
#endif
#ifdef IFOPSH_WITH_ROCKSDB
    // Batch every instance's keys; native rollback restores their visibility.
    rocksdb::WriteBatch batch;
    for (auto id : ids) {
        const auto prefix = rocksdb_key::instance(true, id);
        erase_range(prefix, rocksdb_key::upper_bound(prefix), &batch);
    }
    if (!transaction) {
        check_rocksdb_status(db->Write(wopts, &batch));
    }

#endif
}

express::base ifcopenshell::impl::in_memory_file_storage::instance_by_id(int id)
{
    auto it = byid_.find(id);
    if (it == byid_.end()) {
        throw exception("Instance #" + boost::lexical_cast<std::string>(id) + " not found");
    }
    return express::base(it->second);
}

// Native transaction implementation generated with the assistance of an AI coding tool.
struct ifcopenshell::file::transaction_log {
    struct edit {
        express::base instance;
        in_memory_attribute_storage value{1};
    };
    struct lifetime {
        express::base instance;
        bool present;
#ifdef IFOPSH_SAFE_INSTANCE
        shared_pointer_type retained;
#else
        std::unique_ptr<instance_data> retained;
#endif
        void retain(const shared_pointer_type& data) {
#ifdef IFOPSH_SAFE_INSTANCE
            retained = data;
#else
            retained.reset(data);
#endif
        }
        void attach(impl::in_memory_file_storage& storage, uint32_t id) {
#ifdef IFOPSH_SAFE_INSTANCE
            storage.byid_.emplace(id, retained);
            retained->storage_->set_alive(true);
            retained.reset();
#else
            storage.byid_.emplace(id, retained.get());
            retained->storage_->set_alive(true);
            retained.release();
#endif
        }
    };
    struct delta {
        std::map<std::pair<uint32_t, size_t>, edit> edits;
        std::map<uint32_t, lifetime> lifetimes;
    };
    // Boundary lookups describe the state opposite the layer's saved values.
    // Keeping them explicit permits compacting active, history, or redo layers.
    static void compact_transaction(delta& layer,
                                    const std::function<attribute_value(const express::base&, size_t)>& attribute_at_boundary,
                                    const std::function<bool(uint32_t)>& present_at_boundary);

    impl::in_memory_file_storage* storage;
    std::unique_ptr<delta> active;
    std::vector<std::unique_ptr<delta>> history, future;
    delta* replaying = nullptr;

    explicit transaction_log(impl::in_memory_file_storage* s) : storage(s) {}
    void invalidate() {
        history.clear();
        future.clear();
    }
};

void ifcopenshell::instance_data::require_existence() const {
    if (storage_) {
        if (storage_->alive() || (file_ && file_->transactions_ && file_->transactions_->replaying)) {
            return;
        }
        throw std::runtime_error("Trying to access deleted instance reference");
    }
#ifdef IFOPSH_WITH_ROCKSDB
    if (file_) {
        if (auto* storage = std::get_if<impl::rocks_db_file_storage>(&file_->storage_)) {
            storage->require_existence(declaration_, id_ ? id_ : identity_);
        }
    }
#endif
    // Unmaterialized in-memory instances remain alive. Detachment materializes
    // their storage before clearing the flag, so no map lookup is needed here.
}

void ifcopenshell::file::transaction_log::compact_transaction(delta& layer,
                                                              const std::function<attribute_value(const express::base&, size_t)>& attribute_at_boundary,
                                                              const std::function<bool(uint32_t)>& present_at_boundary) {
    for (auto it = layer.edits.begin(); it != layer.edits.end();) {
        auto& edit = it->second;
        bool equal = attribute_value(&edit.value, 0).apply_visitor([&](const auto& before) {
            return attribute_at_boundary(edit.instance, it->first.second).apply_visitor([&](const auto& after) -> bool {
                using T = std::decay_t<decltype(before)>;
                using U = std::decay_t<decltype(after)>;
                if constexpr (!std::is_same_v<T, U>) {
                    return false;
                } else if constexpr (std::is_same_v<T, blank> || std::is_same_v<T, derived>) {
                    return true;
                } else if constexpr (std::is_same_v<T, enumeration_reference>) {
                    return before.enumeration() == after.enumeration() && before.index() == after.index();
                } else if constexpr (std::is_same_v<T, boost::logic::tribool>) {
                    return (boost::logic::indeterminate(before) && boost::logic::indeterminate(after)) || bool(before == after);
                } else {
                    return before == after;
                }
            });
        });
        if (equal) {
            it = layer.edits.erase(it);
        } else {
            ++it;
        }
    }
    for (auto it = layer.lifetimes.begin(); it != layer.lifetimes.end();) {
        if (it->second.present == present_at_boundary(it->first)) {
            it = layer.lifetimes.erase(it);
        } else {
            ++it;
        }
    }
}

void ifcopenshell::file::enable_transaction_log(bool enabled) {
    if (std::holds_alternative<impl::rocks_db_file_storage>(storage_)) {
        throw exception("RocksDB supports begin/commit/rollback, not a transaction history log");
    }
    if (batch_mode_ || (transactions_ && transactions_->active)) {
        throw exception("Finish the transaction and deletion batch before changing logging");
    }
    if (!enabled) {
        transactions_.reset();
    } else if (!transactions_) {
        auto* storage = std::get_if<impl::in_memory_file_storage>(&storage_);
        if (!storage) {
            throw exception("Native transactions currently require in-memory storage");
        }
        transactions_ = std::make_shared<transaction_log>(storage);
    }
}

void ifcopenshell::file::check_transaction_id_(int id) const {
    const auto reserved = [id](const transaction_log::delta& delta) {
        auto it = delta.lifetimes.find(id);
        return it != delta.lifetimes.end() && bool(it->second.retained);
    };
    const auto& log = *transactions_;
    if ((log.active && reserved(*log.active)) ||
        std::any_of(log.history.begin(), log.history.end(), [&](const auto& delta) { return reserved(*delta); }) ||
        std::any_of(log.future.begin(), log.future.end(), [&](const auto& delta) { return reserved(*delta); })) {
        throw exception("Instance ID is reserved by the transaction log");
    }
}

void ifcopenshell::file::begin_transaction() {
    if (auto* storage = std::get_if<impl::rocks_db_file_storage>(&storage_)) {
        storage->begin_transaction();
        return;
    }
    if (!transactions_) {
        enable_transaction_log();
    }
    if (batch_mode_ || transactions_->active) {
        throw exception("Cannot begin a nested transaction or begin inside a deletion batch");
    }
    transactions_->active = std::make_unique<transaction_log::delta>();
}

void ifcopenshell::file::record_attribute_edit(const express::base& instance, size_t index) {
    auto& log = *transactions_;
    if (log.replaying) {
        return;
    }
    if (!log.active) {
        log.invalidate();
        return;
    }
    auto life = log.active->lifetimes.find(instance.id());
    if (instance.id() && life != log.active->lifetimes.end() && !life->second.present) {
        return; // Newly created objects themselves retain their final values.
    }
    auto key = std::make_pair(instance.identity(), index);
    auto result = log.active->edits.try_emplace(key);
    if (result.second) {
        result.first->second.instance = instance;
        instance.get_attribute_value(index).apply_visitor([&](const auto& value) {
            result.first->second.value.set(0, value);
        });
    }
}

void ifcopenshell::file::record_creation_(const express::base& instance) {
    auto& log = *transactions_;
    if (log.replaying || !instance.id()) {
        return;
    }
    if (log.active) {
        log.active->lifetimes.emplace(instance.id(), transaction_log::lifetime{instance, false});
    } else {
        log.invalidate();
    }
}

void ifcopenshell::file::record_deletion_(const express::base& instance) {
    auto& log = *transactions_;
    if (log.replaying) {
        return;
    }
    if (!log.active) {
        log.invalidate();
        return;
    }
    log.active->lifetimes.try_emplace(instance.id(), transaction_log::lifetime{instance, true});
}

bool ifcopenshell::file::retain_deleted_instance_(uint32_t id) {
    auto& log = *transactions_;
    auto* delta = log.replaying ? log.replaying : log.active.get();
    if (!delta) {
        return false;
    }
    auto life = delta->lifetimes.find(id);
    if (!log.replaying && !life->second.present) {
        // A newly created instance never existed at either boundary. Coalesce
        // its deletion now, so replay needs no lifetime compaction at commit.
        delta->lifetimes.erase(life);
        return false;
    }
    life->second.retain(log.storage->byid_.at(id));
    return true;
}

size_t ifcopenshell::file::transaction_operation_count() const {
    if (std::holds_alternative<impl::rocks_db_file_storage>(storage_)) {
        throw exception("RocksDB supports begin/commit/rollback only; undo/redo history is unavailable");
    }
    if (!transactions_) {
        return 0;
    }
    auto& log = *transactions_;
    auto* delta = log.active ? log.active.get() : (log.history.empty() ? nullptr : log.history.back().get());
    return delta ? delta->edits.size() + delta->lifetimes.size() : 0;
}

void ifcopenshell::file::commit_transaction() {
    if (auto* storage = std::get_if<impl::rocks_db_file_storage>(&storage_)) {
        storage->commit_transaction();
        return;
    }
    if (!transactions_ || !transactions_->active) {
        return;
    }
    if (batch_mode_) {
        throw exception("Finish the deletion batch before committing the transaction");
    }
    auto& log = *transactions_;
    auto& delta = *log.active;
    if (!delta.edits.empty() || !delta.lifetimes.empty()) {
        log.future.clear();
        log.history.push_back(std::move(log.active));
    }
    log.active.reset();
}

void ifcopenshell::file::exchange_transaction_(bool redo) {
    auto& log = *transactions_;
    auto& source = redo ? log.future : log.history;
    auto& target = redo ? log.history : log.future;
    auto& delta = *source.back();
    log.replaying = &delta;
    struct reset_flag {
        transaction_log::delta*& flag;
        ~reset_flag() { flag = nullptr; }
    } reset{log.replaying};

    // Attach every missing object first, so cycles and cross references work.
    for (auto& p : delta.lifetimes) {
        auto& life = p.second;
        if (life.present) {
            life.attach(*log.storage, p.first);
            add_type_ref(life.instance);
        }
    }
    for (auto& p : delta.lifetimes) {
        auto& life = p.second;
        if (life.present) {
            build_inverses_(life.instance);
            if (ifcroot_type_ && life.instance.declaration().is(*ifcroot_type_) && !life.instance.get_attribute_value(0).isNull()) {
                byguid_.insert({(std::string)life.instance.get_attribute_value(0), life.instance});
            }
        }
    }
    for (auto& p : delta.edits) {
        auto& edit = p.second;
        auto index = p.first.second;
        in_memory_attribute_storage current(1);
        edit.instance.get_attribute_value(index).apply_visitor([&](const auto& value) { current.set(0, value); });
        attribute_value(&edit.value, 0).apply_visitor([&](const auto& value) {
            edit.instance.set_attribute_value(index, value);
        });
        edit.value = std::move(current);
    }
    // All surviving forward attributes now contain their target values.
    // Batch the detachments so references between deleted objects are retained.
    batch();
    for (auto& p : delta.lifetimes) {
        if (!p.second.present && log.storage->byid_.count(p.first)) {
            remove_entity(p.second.instance);
        }
    }
    unbatch();
    for (auto& p : delta.lifetimes) {
        p.second.present = !p.second.present;
    }
    target.push_back(std::move(source.back()));
    source.pop_back();
}

bool ifcopenshell::file::undo() {
    if (std::holds_alternative<impl::rocks_db_file_storage>(storage_)) {
        throw exception("RocksDB supports begin/commit/rollback only; undo/redo history is unavailable");
    }
    if (!transactions_) {
        return false;
    }
    if (batch_mode_ || transactions_->active) {
        throw exception("Finish the active transaction and deletion batch before undo");
    }
    if (transactions_->history.empty()) {
        return false;
    }
    exchange_transaction_(false);
    return true;
}

bool ifcopenshell::file::redo() {
    if (std::holds_alternative<impl::rocks_db_file_storage>(storage_)) {
        throw exception("RocksDB supports begin/commit/rollback only; undo/redo history is unavailable");
    }
    if (!transactions_) {
        return false;
    }
    if (batch_mode_ || transactions_->active) {
        throw exception("Finish the active transaction and deletion batch before redo");
    }
    if (transactions_->future.empty()) {
        return false;
    }
    exchange_transaction_(true);
    return true;
}

void ifcopenshell::file::rollback_transaction() {
    if (auto* storage = std::get_if<impl::rocks_db_file_storage>(&storage_)) {
        storage->rollback_transaction();
        entity_file_map_.clear();
        return;
    }
    if (!transactions_ || !transactions_->active) {
        return;
    }
    if (batch_mode_) {
        throw exception("Finish the deletion batch before rolling back the transaction");
    }
    auto& log = *transactions_;
    // Keep an existing redo branch when cancelling edits.
    auto future = std::move(log.future);
    log.history.push_back(std::move(log.active));
    exchange_transaction_(false);
    log.future = std::move(future);
}

ifcopenshell::file::~file() { transactions_.reset(); }

ifcopenshell::filetype ifcopenshell::guess_file_type(const std::string& fn) {
    namespace fs = std::filesystem;

    // The error_code overloads report inaccessible paths as "not there"
    // instead of throwing, matching the previous stat()-based behaviour.
    std::error_code ec;
    const fs::path path(ifcopenshell::path::from_utf8(fn));
    if (!fs::exists(path, ec)) {
        // @todo this is just weird, but for consistency with earlier behaviour
        // for now the only intent for this function is to auto-detect RocksDB
        return FT_IFCSPF;
    }

    if (fs::is_directory(path, ec)) {
        // Typical RocksDB file to look for
        const auto currentFile = path / "CURRENT";

        if (!fs::is_regular_file(currentFile, ec)) {
            return FT_UNKNOWN;
        }

        std::ifstream infile(currentFile);
        if (!infile) {
            return FT_UNKNOWN;
        }

        std::string line;
        if (!std::getline(infile, line)) {
            return FT_UNKNOWN;
        }

        // RocksDB's CURRENT file typically contains a line like "MANIFEST-000001".
        if (line.find("MANIFEST-") == 0) {
            return FT_ROCKSDB;
        }

        return FT_UNKNOWN;
    } else {
        // @todo just return SPF for now, but ideally this will be augmented with all other options
        return FT_IFCSPF;
    }
}

express::base ifcopenshell::impl::rocks_db_file_storage::create(const ifcopenshell::declaration* decl) {
#ifndef IFOPSH_WITH_ROCKSDB
    (void)decl;
    throw exception("RocksDB support not compiled in");
#else
    // Mirrors in_memory_file_storage::create(). The instance's attributes
    // live in the database (written by set_attribute_value(), read back on
    // access), so the cache only has to keep the identity of the handle
    // stable: assert_existance() can reload it from the type record that
    // add_type_ref() writes.
    uint32_t instance_name;
    if (decl->as_entity() != nullptr) {
        if (!id_counter_recalculated_) {
            file->recalculate_id_counter();
            id_counter_recalculated_ = true;
        }
        instance_name = file->fresh_id();
    } else if (decl->as_type_declaration() != nullptr) {
        instance_name = 0;
    } else {
        throw std::runtime_error("Requires and entity or type declaration");
    }
    auto data = ifcopenshell::make_pointer_type<instance_data>(file, decl, instance_name, rocks_db_attribute_storage{});
    data->populate_derived_();
    {
        std::lock_guard<std::mutex> lock(instance_cache_mutex_);
        // The identity counter is process-local; reopened databases may already
        // contain an inline value under the next identity.
        std::string existing;
        while (!instance_name && (type_instance_cache_.count(data->identity()) ||
                                  get(rocksdb_key::type_record(false, data->identity()), &existing).ok())) {
#ifndef IFOPSH_SAFE_INSTANCE
            delete data;
#endif
            data = ifcopenshell::make_pointer_type<instance_data>(file, decl, instance_name, rocks_db_attribute_storage{});
        }
        if (instance_name) {
            instance_cache_.insert({instance_name, data});
        } else {
            type_instance_cache_.insert({data->identity(), data});
        }
    }

    express::base inst(data);
    add_type_ref(inst);
    // Initialize only newly created objects, after their type record exists.
    if (auto* entity = decl->as_entity()) {
        const auto& derived = entity->derived();
        for (size_t i = 0; i < derived.size(); ++i) {
            if (derived[i]) {
                data->set_attribute_value(i, ifcopenshell::derived{});
            }
        }
    }
    return inst;
#endif
}

express::base ifcopenshell::impl::in_memory_file_storage::create(const ifcopenshell::declaration* decl, int id) {
    uint32_t instance_name;
    if (decl->as_entity() != nullptr) {
        instance_name = id == -1 ? (int)file->fresh_id() : id;
    } else if (decl->as_type_declaration() != nullptr) {
        instance_name = 0;
    } else {
        throw std::runtime_error("Requires and entity or type declaration");
    }
    auto data = ifcopenshell::make_pointer_type<instance_data>(file, decl, instance_name, decl->as_entity() ? in_memory_attribute_storage(decl->as_entity()->attribute_count()) : in_memory_attribute_storage(1));
    data->populate_derived_();
    if (instance_name) {
        byid_.insert({instance_name, data});
    } else {
        tbyid_.insert({data->identity(), data});
    }

    express::base inst(data);
    add_type_ref(inst);

    return inst;
}

express::base ifcopenshell::file::create(const ifcopenshell::declaration* decl, int id) {
    if (id != -1 && !std::holds_alternative<impl::in_memory_file_storage>(storage_)) {
        throw exception("Explicit instance IDs are only supported by in-memory storage");
    }
    if (id != -1 && transactions_) {
        // IDs held by history must not be reused.
        check_transaction_id_(id);
    }
    if (id != -1) {
        if (decl->as_entity() == nullptr) {
            throw ifcopenshell::exception("Assigning instance id during creation is only valid for entity declarations");
        }
        bool id_already_exists = false;
        try {
            if (check_existance_before_adding) {
                instance_by_id(id);
                id_already_exists = true;
            }
        } catch (...) {
        }
        if (id_already_exists) {
            throw ifcopenshell::exception("An instance with id " + boost::lexical_cast<std::string>(id) + " is already part of this file");
        }
        if ((unsigned)id > max_id_) {
            max_id_ = (unsigned)id;
        }
    }

    auto result = std::visit([&](auto& m) -> express::base {
        if constexpr (std::is_same_v<std::decay_t<decltype(m)>, impl::in_memory_file_storage>) {
            return m.create(decl, id);
        } else if constexpr (std::is_same_v<std::decay_t<decltype(m)>, impl::rocks_db_file_storage>) {
            return m.create(decl);
        } else {
            return express::base{};
        }
    },
                             storage_);
    if (transactions_) {
        record_creation_(result);
    }
    return result;
}
