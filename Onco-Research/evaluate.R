args <- commandArgs(TRUE)
stopifnot(length(args) == 1L)
out <- args[[1L]]
splits <- read.csv(file.path(out, "split.csv"))
predictions <- read.csv(file.path(out, "test_predictions.csv"))
stopifnot(!anyDuplicated(splits$model_id),
          all(lengths(lapply(split(splits$split, splits$group_id), unique)) == 1L),
          setequal(predictions$model_id, splits$model_id[splits$split == "test"]))
group <- splits$group_id[match(predictions$model_id, splits$model_id)]
indices <- split(seq_len(nrow(predictions)), group)
set.seed(720)
comparisons <- c("ridge", "lineage")
results <- lapply(comparisons, function(reference) {
  delta <- abs(predictions$observed - predictions$mlp) -
    abs(predictions$observed - predictions[[reference]])
  draws <- replicate(2000, {
    rows <- unlist(indices[sample.int(length(indices), replace = TRUE)], use.names = FALSE)
    mean(delta[rows])
  })
  limits <- quantile(draws, c(.025, .975), names = FALSE)
  data.frame(comparison = paste("mlp vs", reference), difference_mae = mean(delta),
             lower_95 = limits[1], upper_95 = limits[2], test_groups = length(indices))
})
summary <- do.call(rbind, results)
print(table(splits$split))
print(summary, row.names = FALSE)
write.csv(summary, file.path(out, "paired_bootstrap.csv"), row.names = FALSE)
